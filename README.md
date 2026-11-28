# Engineer's Notebook

## Installation sous Windows

Le navigateur intégré utilise CEF Python 147.0.dev1324, une version de
développement fournie ici pour Windows x64. Il faut utiliser un interpréteur
Python x64 (Python 3.13 conseillé), y compris sur un PC Windows ARM.

Dans PowerShell, depuis le dossier du projet :

```powershell
py -3.13 -c "import sysconfig; print(sysconfig.get_platform())"
py -3.13 -m pip install -r requirements.txt
py -3.13 main.py
```

La première installation télécharge le wheel CEF (environ 176 Mo). La première
utilisation de CEF peut aussi télécharger des ressources de Chromium.

## Lancer dans le navigateur avec Pygbag

Installez les dépendances ci-dessus, puis lancez le serveur Pygbag :

```powershell
py -3.13 -m pygbag main.py
```

Ouvrez ensuite http://localhost:8000. Le navigateur intégré CEF est désactivé
dans la version web ; le bouton **Web** affiche le message correspondant.

## Navigateur intégré

Cliquez sur **Web** dans la barre du canvas, saisissez une adresse HTTP/HTTPS,
puis appuyez sur Entrée ou sur **Aller**. **Canvas** ou Échap ferme le panneau
web et revient au dessin, qui reste intact. Le défilement tactile vertical est
pris en charge dans la page.

La palette propose 30 couleurs : 26 teintes du spectre visible, espacées du
violet au rouge, puis le noir et les gris, avec le blanc pour la gomme.
