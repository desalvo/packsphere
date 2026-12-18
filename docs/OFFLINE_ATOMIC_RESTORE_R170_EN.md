# Offline atomic restore — r170

Offline bundle staging is atomically published only after all artifact files are restored and fsynced. Linux renameat2 no-replace prevents clobbering an existing destination. This does not provide online cross-store consistency.
