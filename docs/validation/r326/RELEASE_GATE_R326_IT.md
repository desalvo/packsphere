# r326: audit di release e stato GitHub

- Release check fail-closed con e senza `-O` e supporto manifest `.yaml`/`.yml` annidati.
- Difetto preesistente: `deploy/mirror-cronjob.yaml` usava `desalvo/packsphere:0.1.0-r301` nel cumulativo r325. Corretto a r326.
- `python -m pytest -q tests/test_r326_release_gate.py tests/test_release_contract.py tests/test_oci_maintenance_release.py`: 9 passed.
- `python -O scripts/check_release.py`: PASS 0.1.0-r326.
- Suite completa su r325 pre-modifica: 1539 passed, 1 warning in 176.17s; **non** dichiarare questo risultato come full suite r326.
- Ruff disponibile: NO. GitHub CI sul codice: NO, perché l'import completo è ancora pendente.
- La percentuale di prodotto resta 44.2% come stima pesata storica.
