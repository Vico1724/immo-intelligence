# Immo Intelligence

Application statique pour usage personnel. Le navigateur ouvre le catalogue chiffré avec Web Crypto et vérifie les changements à chaque retour au premier plan et toutes les dix minutes. Une lecture en cours est préservée jusqu’au clic sur Actualiser. Les favoris et notes restent propres au navigateur.

## Mise à jour

GitHub Actions lance la collecte à 8 h 30, heure de Paris. L'heure de début peut varier. Une exécution manuelle est disponible sous Actions, Immo Intelligence, Run workflow. Décocher la recherche pour republier le dernier instantané. Le site utilise Pages avec GitHub Actions comme source. Le secret IMMO_KEY contient 32 octets aléatoires encodés en base64url sans remplissage. Ne jamais le committer. Ne pas donner les droits d'écriture sur ce dépôt à un tiers. Un éditeur du site pourrait modifier le code de déchiffrement.

Les pages publiques de vente Orpi et Century 21 sont lues sans authentification et dans la limite de la première page par type et par commune. Les données manquantes ne sont pas inventées. Les offres déjà vues sont conservées et les annonces similaires sont signalées. Le catalogue ne garantit ni la disponibilité, ni une recherche exhaustive. En cas de panne totale, le déploiement s'arrête pour conserver le dernier état. Pour les sources partielles, consulter Sources dans l'application. Les autres portails restent en historique.

## Alertes facultatives

Pour Leboncoin, créer des alertes de vente envoyées à une boîte Gmail dédiée. Dans Settings, Secrets and variables, Actions, enregistrer IMMO_MAIL et IMMO_MAIL_PASSWORD avec l'adresse dédiée et son mot de passe d’application Google. Ne pas utiliser le mot de passe du compte. Les alertes HTML reçues depuis sept jours sont consultées en lecture seule. Seules les cartes avec lien direct et caractéristiques reconnues sont importées. Les liens de suivi et les formats incomplets ne sont pas suivis. Un changement de format peut nécessiter un ajustement du parseur. Ne pas activer l'option si ces accès ne conviennent pas.

## Vérification

Le processus utilise Python, Pillow et Node, sans modèle génératif. Seul le dossier site est publié. L’index chiffré, les paramètres privés et les lots de miniatures sont protégés par AES-256-GCM. Chaque session contrôle les liens historiques, les miniatures et les filtres. En cas de compromission de la clé, les versions précédentes du dépôt public restent accessibles. Créer alors un nouveau catalogue avec une nouvelle clé.
