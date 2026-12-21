# leakhalt

[English](README.md)

leakhalt bloque un commit git qui contient une clé API, un token ou un fichier `.env`, et explique comment corriger.

![Terminal montrant un commit bloqué par leakhalt](docs/commit.png)

## Installation

Il faut Python 3.11 ou plus récent, git et [pipx](https://pipx.pypa.io).

```
pipx install git+https://github.com/0qjr/leakhalt
```

Puis, dans chaque dépôt à protéger :

```
leakhalt install
```

## Utilisation

### Commit bloqué

```
$ git commit -m "Add payment"
.env:1  Fichier .env ajouté au commit
  Correction : Lancez git rm --cached sur ce fichier, puis ajoutez le à .gitignore. Si le secret a déjà été partagé, révoquez le chez son fournisseur.
  Faux positif : leakhalt ignore fdb7ed5bee566e72bdf499a3

payment.py:1  Clé secrète Stripe, mode live
  Valeur : sk_l********
  Correction : Déplacez la valeur dans une variable d'environnement, puis ajoutez à nouveau le fichier avec git add. Si le secret a déjà été partagé, révoquez le chez son fournisseur.
  Faux positif : leakhalt ignore 71e06e896cfc29739599bac9

2 secrets trouvés.
```

Seuls les 4 premiers caractères d'un secret sont affichés. Si le secret est déjà dans le dernier commit, le message conseille de le révoquer, car le retirer du code ne le retire pas de l'historique.

### Commandes

| Commande | Effet |
|---|---|
| `leakhalt install` | Ajoute le hook `pre-commit` au dépôt courant |
| `leakhalt uninstall` | Le retire |
| `leakhalt scan [chemin]` | Analyse un dossier ou un fichier, le dossier courant par défaut |
| `leakhalt scan --staged` | Analyse ce qui va être commité |
| `leakhalt ignore <empreinte>` | Accepte un faux positif précis |

`scan` accepte `--json` :

```
$ leakhalt scan --json --lang en
{
  "findings": [
    {
      "file": "payment.py",
      "line": 1,
      "type": "stripe_live_key",
      "preview": "sk_l********",
      "fingerprint": "71e06e896cfc29739599bac9",
      "already_committed": false,
      "advice": "Move the value to an environment variable, then stage the file again. If it was ever shared, revoke the secret at its provider."
    }
  ],
  "unreadable_files": []
}
```

| Code de sortie | Sens |
|---|---|
| 0 | Rien trouvé |
| 1 | Secret trouvé |
| 2 | Erreur d'exécution |

### Ce qui est détecté

* Tokens de bot et adresses de webhook Discord
* Clés secrètes Stripe, live ou test
* Tokens GitHub
* Clés d'accès AWS
* Clés API Google
* Clés privées PEM
* Fichiers `.env` et `.env.*` ajoutés à un commit, sauf `.env.example`
* Valeurs aléatoires affectées à des noms comme `password`, `secret`, `token` ou `api_key`

`--staged` lit le contenu enregistré dans l'index git, pas le fichier du disque. Un secret ajouté à l'index puis retiré seulement du disque est donc trouvé.

### Hook déjà présent

leakhalt ne modifie jamais un hook `pre-commit` créé par autre chose. Il affiche la ligne à y ajouter :

```
leakhalt scan --staged || exit $?
```

Le réglage `core.hooksPath` de git est respecté. S'il pointe hors du dépôt, `install` prévient que le hook s'applique à tous les dépôts qui utilisent ce dossier.

## Configuration

Les faux positifs sont enregistrés dans `.leakhaltignore`, à la racine du dépôt, sous forme d'empreintes. Commitez ce fichier pour les partager. Une empreinte couvre une valeur dans un fichier : elle reste valable quand la ligne se déplace, pas quand le fichier est renommé.

Les messages suivent la langue du système. `--lang en` ou `--lang fr` la change pour une commande.

leakhalt n'envoie rien sur le réseau.

## Limites connues

* Le nombre de règles est volontairement réduit. [Gitleaks](https://github.com/gitleaks/gitleaks) est une alternative plus complète : il connaît beaucoup plus de formats et analyse tout l'historique git.
* L'historique n'est pas analysé. Seul le dernier commit est lu, pour savoir si un secret trouvé s'y trouve déjà.
* `git commit --no-verify` contourne le hook, et git ne le lance pas pour une fusion automatique.
* Un mot de passe sans chiffre, de moins de 12 caractères ou fait de plusieurs mots n'est pas détecté.
* Les valeurs sans guillemets ne sont lues que dans les fichiers de configuration comme `.env`, `.yml`, `.ini`, `.sh` ou `Dockerfile`.
* Les fichiers binaires, `.git`, `node_modules` et les environnements virtuels sont ignorés.
* `leakhalt scan` lit aussi les fichiers exclus par `.gitignore`, et peut donc signaler le contenu de votre `.env` local.
* Une empreinte ne contient pas le secret, mais quelqu'un pourrait s'en servir pour vérifier une supposition. N'ignorez pas un vrai mot de passe faible.

## Développement

```
python -m venv .venv
```

Activez l'environnement, puis :

```
pip install -e ".[dev]"
ruff check .
pytest
```

Les faux secrets des tests sont assemblés pendant l'exécution. Aucun n'est écrit en entier dans un fichier.

## Licence

[MIT](LICENSE)
