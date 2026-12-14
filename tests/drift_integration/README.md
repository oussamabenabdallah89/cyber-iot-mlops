# Intégration Evidently

Ces tests s'exécutent explicitement avec `.venv-drift` ou `Dockerfile.drift`.
Le dossier n'est pas un paquet Python : la découverte de la suite API ne le parcourt pas.
Le job CI dédié exécute les deux tests avec Evidently réellement installé ; aucun test n'est ignoré.
