"""Fail-closed, read-only readiness gate for an offline staged disaster recovery.

This tool deliberately does not start services, switch pointers, or infer the
state of a remote PostgreSQL/S3 service from local checkpoint metadata.
"""
from __future__ import annotations

import argparse
import json

from pathlib import Path

from . import recovery_run, recovery_set, s3_recovery, s3_bucket_configuration, recovery_postgres, recovery_pg_evidence


def assess(attestation, bundle, s3_export, destination, *, bucket_configuration=None,
           postgres_verified=False, s3_verified=False, secrets_verified=False,
           bucket_configuration_verified=False,
           writers_stopped=False, operator_approved=False, s3_client=None, s3_bucket=None, strict_s3=True,
           hmac_key_file=None, require_authentication=False,
           require_live_s3=False, require_live_bucket_configuration=False,
           postgres_url=None, expected_postgres_database=None, require_live_postgres=False,
           postgres_content_evidence=None, postgres_content_key_file=None, require_postgres_content=False,
           strict_activation=False):
    """Return evidence and blocking checks without performing external writes."""
    if strict_activation:
        # Strict mode never accepts manual checkboxes as evidence for remote data.
        require_authentication = True
        require_live_s3 = True
        require_live_postgres = True
        require_postgres_content = True
        if bucket_configuration is not None:
            require_live_bucket_configuration = True
    # Validate explicit destination identity before any remote calls or staging reads.
    if expected_postgres_database is not None:
        if (not isinstance(expected_postgres_database, str) or
                not expected_postgres_database.strip() or
                '\x00' in expected_postgres_database):
            raise ValueError('Invalid expected PostgreSQL database identity')
        if not postgres_url:
            raise ValueError('Expected PostgreSQL database identity requires a live URL')
    # A strict gate must have all independently verifiable inputs before any I/O.
    # A recorded operator checkbox is never a substitute for an actual probe.
    if strict_activation:
        missing = []
        for label, present in (
            ('authenticated attestation key', bool(hmac_key_file)),
            ('PostgreSQL destination URL', bool(postgres_url)),
            ('PostgreSQL content evidence', bool(postgres_content_evidence)),
            ('PostgreSQL content HMAC key', bool(postgres_content_key_file)),
            ('S3 client and bucket', s3_client is not None and bool(s3_bucket)),
        ):
            if not present:
                missing.append(label)
        if bucket_configuration is not None and s3_client is None:
            missing.append('independent S3 bucket configuration verification')
        if missing:
            raise ValueError('Strict activation missing independent inputs: ' + ', '.join(missing))
    certified = recovery_set.verify(attestation, bundle, s3_export,
                                    bucket_configuration=bucket_configuration,
                                    hmac_key_file=hmac_key_file, require_authentication=require_authentication)
    root = Path(destination).absolute()
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Staged destination must be an existing real directory')
    staged = recovery_run.verify_staged(attestation, bundle, s3_export, root,
                                        bucket_configuration=bucket_configuration,
                                        hmac_key_file=hmac_key_file,
                                        require_authentication=require_authentication)
    if (s3_client is None) != (s3_bucket is None):
        raise ValueError('S3 client and bucket must be provided together')
    if (require_live_s3 or require_live_bucket_configuration) and s3_client is None:
        raise ValueError('Independent remote verification requires an S3 client and bucket')
    if require_live_bucket_configuration and bucket_configuration is None:
        raise ValueError('Live bucket configuration check requires an attested bucket configuration')
    remote_result = None
    if s3_client is not None:
        # Read-only, independently observed state takes precedence over self-attestation.
        remote_result = s3_recovery.verify_target_s3(s3_client, s3_bucket, s3_export, strict=strict_s3)
        if (not isinstance(remote_result, dict) or
                any(type(remote_result.get(k)) is not int or remote_result[k] < 0
                    for k in ('missing', 'unexpected', 'verified'))):
            raise ValueError('Invalid independent S3 verification result')
        if (remote_result.get('complete') is not True or remote_result.get('missing') != 0
                or remote_result.get('unexpected') != 0
                or remote_result.get('verified') != certified['s3_objects']):
            raise ValueError('S3 destination does not match the attested recovery set')
    configuration_result = None
    if require_live_bucket_configuration:
        configuration_result = s3_bucket_configuration.compare_remote(s3_client, s3_bucket, bucket_configuration)
        if (not isinstance(configuration_result, dict) or
                configuration_result.get('complete') is not True or
                type(configuration_result.get('mismatches')) is not list or
                configuration_result['mismatches']):
            raise ValueError('Live S3 bucket configuration does not match the attested configuration')
    if require_live_postgres and not postgres_url:
        raise ValueError('Independent PostgreSQL verification requires a destination URL')
    live_postgres = None
    if postgres_url is not None:
        live_postgres = recovery_postgres.verify_destination(
            postgres_url, expected_database=expected_postgres_database)
        if not isinstance(live_postgres, dict) or live_postgres.get('primary') is not True:
            raise ValueError('Live PostgreSQL destination was not independently verified')
    if require_postgres_content and not postgres_content_evidence:
        raise ValueError('Independent PostgreSQL content evidence is required')
    content_result = None
    if postgres_content_evidence is not None:
        if not postgres_url or not postgres_content_key_file:
            raise ValueError('PostgreSQL URL and content evidence HMAC key are required')
        from .recovery_set import _read_pinned, _key_material
        def unique_pairs(pairs):
            result = {}
            for name, value in pairs:
                if name in result:
                    raise ValueError('Duplicate content evidence JSON key')
                result[name] = value
            return result
        envelope = json.loads(_read_pinned(postgres_content_evidence, maximum=65536),
                              object_pairs_hook=unique_pairs,
                              parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Non-finite PostgreSQL evidence value')))
        if strict_activation:
            expected = envelope.get('evidence') if isinstance(envelope, dict) else None
            if not isinstance(expected, dict) or expected.get('format') != recovery_pg_evidence.SCHEMA_FORMAT:
                raise ValueError('Strict activation requires complete v3 PostgreSQL schema evidence')
            if (expected_postgres_database is not None and
                    expected.get('database') != expected_postgres_database):
                raise ValueError('PostgreSQL content evidence database identity mismatch')
            if set(expected) != {'format', 'database', 'tables', 'columns', 'sequences'}:
                raise ValueError('Strict activation requires complete v3 inventory')
            if not isinstance(expected['tables'], dict) or not expected['tables']:
                raise ValueError('Strict activation requires a nonempty PostgreSQL table inventory')
            recovery_pg_evidence._validate_schema_evidence(expected, expected['tables'])
        content_result = recovery_pg_evidence.compare(envelope, postgres_url, _key_material(postgres_content_key_file))
        if not isinstance(content_result, dict) or content_result.get('content_equivalence_verified') is not True:
            raise ValueError('PostgreSQL content comparison did not confirm equivalence')
        if strict_activation and content_result.get('schema_equivalence_verified') is not True:
            raise ValueError('PostgreSQL content comparison did not confirm equivalence')
    checks = {
        'staging_checkpoint_integrity': True,
        **({'postgres_content_verified': content_result is not None} if require_postgres_content else {}),
        'postgres_imported': staged['database_imported_recorded'] is True,
        'postgres_independently_verified': (live_postgres is not None if require_live_postgres else
                                             (live_postgres is not None or postgres_verified is True)),
        's3_target_independently_verified': (remote_result is not None if require_live_s3 else
                                            (remote_result is not None or s3_verified is True)),
        'secrets_independently_verified': secrets_verified is True,
        'writers_confirmed_stopped': writers_stopped is True,
        'operator_approved': operator_approved is True,
    }
    if certified.get('bucket_configuration') is not None:
        # Presence and integrity are NOT proof that the configuration was applied.
        checks['bucket_configuration_independently_verified'] = (configuration_result is not None if require_live_bucket_configuration
                                                                  else bucket_configuration_verified is True)
    result = {
        'format': 'packsphere-recovery-readiness-v1',
        'ready_for_manual_activation': all(checks.values()),
        'checks': checks,
        'bundle_sha256': certified['bundle_sha256'],
        's3_objects': certified['s3_objects'],
        'activation_performed': False,
        'independent_s3_required': require_live_s3 is True,
        'strict_activation_policy': strict_activation is True,
        'independent_postgres_required': require_live_postgres is True,
        'postgres_verification_mode': 'live-read-only' if live_postgres else 'operator-attestation',
        'postgres_content_equivalence_verified': content_result is not None,
        'live_bucket_configuration_required': require_live_bucket_configuration is True,
        'bucket_configuration_checked_remotely': configuration_result is not None,
        'blocking_checks': sorted(name for name, passed in checks.items() if not passed),
        's3_verification_mode': 'remote-read-only' if remote_result is not None else 'operator-attestation',
    }
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description='Read-only recovery activation readiness gate')
    parser.add_argument('attestation'); parser.add_argument('bundle')
    parser.add_argument('s3_export'); parser.add_argument('destination')
    parser.add_argument('--bucket-configuration')
    parser.add_argument('--postgres-url', help='Live read-only PostgreSQL destination URL')
    parser.add_argument('--expected-postgres-database')
    parser.add_argument('--require-live-postgres', action='store_true')
    parser.add_argument('--postgres-content-evidence')
    parser.add_argument('--postgres-content-key-file')
    parser.add_argument('--require-postgres-content', action='store_true')
    parser.add_argument('--strict-activation', action='store_true',
                        help='Require authenticated recovery plus independent PostgreSQL, content and S3 verification')
    parser.add_argument('--s3-bucket', help='Perform independent read-only remote bucket verification')
    parser.add_argument('--s3-endpoint-url')
    for option in ('postgres-verified', 's3-verified', 'secrets-verified',
                   'writers-stopped', 'operator-approved', 'bucket-configuration-verified'):
        parser.add_argument('--' + option, action='store_true')
    parser.add_argument('--hmac-key-file')
    parser.add_argument('--require-authentication', action='store_true')
    parser.add_argument('--require-live-s3', action='store_true',
                        help='Require actual read-only S3 enumeration, not an operator checkbox')
    parser.add_argument('--require-live-bucket-configuration', action='store_true',
                        help='Require live S3 configuration comparison against the attested settings')
    args = parser.parse_args(argv)
    try:
        client = None
        if args.s3_bucket:
            import boto3
            client = boto3.client('s3', endpoint_url=args.s3_endpoint_url)
        result = assess(args.attestation, args.bundle, args.s3_export, args.destination,
                        bucket_configuration=args.bucket_configuration,
                        postgres_verified=args.postgres_verified,
                        s3_verified=args.s3_verified,
                        secrets_verified=args.secrets_verified,
                        bucket_configuration_verified=args.bucket_configuration_verified,
                        writers_stopped=args.writers_stopped,
                        operator_approved=args.operator_approved,
                        s3_client=client, s3_bucket=args.s3_bucket,
                        hmac_key_file=args.hmac_key_file,
                        require_authentication=args.require_authentication,
                        require_live_s3=args.require_live_s3,
                        postgres_url=args.postgres_url,
                        expected_postgres_database=args.expected_postgres_database,
                        require_live_postgres=args.require_live_postgres,
                        postgres_content_evidence=args.postgres_content_evidence,
                        postgres_content_key_file=args.postgres_content_key_file,
                        require_postgres_content=args.require_postgres_content,
                        strict_activation=args.strict_activation,
                        require_live_bucket_configuration=args.require_live_bucket_configuration)
        print(json.dumps(result, sort_keys=True))
        return 0 if result['ready_for_manual_activation'] else 3
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        parser.exit(2, f'Recovery readiness failed: {exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())
