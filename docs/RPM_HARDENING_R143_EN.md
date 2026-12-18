# RPM security hardening r143

RPM trust hardening r143: the trusted-key directory and every key file must not be group/other writable. Symlinked Packages directories are rejected. An RPM modified during signature verification is rejected. These checks improve the local signature pipeline but do not replace tests using real APT/DNF clients, private-key operations, or transactional audit.
