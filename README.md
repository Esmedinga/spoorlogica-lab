# Here are your Instructions
Spoorbouwer 1.0

Omschrijving en installatiehandleiding
© 2026 - Ewoud Smedinga
Wat is Spoorbouwer? (Belangrijkste kenmerken)
Spoorbouwer is een lokale, offline desktop-app voor Windows waarmee je zonder te programmeren Arduino-besturing bouwt voor een modelspoorbaan (geschikt voor Arduino Uno en Arduino Mega).
Visueel opbouwen met blokken: Je sleept blokken voor wissels, seinen, bezetmelders, stationstops en pendeltrajecten naar het scherm en vult per blok een overzichtelijk formulier in.
Sein-wissel vergrendeling: Je kunt seinen koppelen aan een of meer wissels. Het sein springt pas op groen of geel als de gekoppelde wissels in de juiste stand liggen en klaar zijn met omlopen.
Automatische code & gekoppelde flowchart: De app genereert direct Arduino-code én een visuele flowchart (inclusief pinnummers). Klik je in de flowchart op een stap, dan licht het bijbehorende stuk code op (en andersom).
Strenge foutcontrole vóór upload: De app blokkeert fouten zoals dubbele of verkeerde pins, conflict tussen servo en motor-PWM, tegenstrijdige acties op hetzelfde wissel of sein, of een sketch die te groot is voor het gekozen board.
Alles-in-één uploaden: Arduino CLI, de Uno/Mega-onderdelen en de Servo-bibliotheek zitten ingebouwd. Je uploadt de code direct via USB naar de Arduino, met een ingebouwde testmodus om eerst zonder board te oefenen.
Startcontrole (Systeemcheck): Bij het opstarten controleert een checklist automatisch de lokale service, de database, Arduino CLI, USB-drivers en de COM-poorten, met directe uitleg als iets nog niet klopt.




Installeren op een Windows-pc (Stappenplan)
Stap 1: Database (MongoDB) regelen
De app slaat al je spoorprojecten op in een MongoDB-database.
Let op: Omdat Spoorbouwer standaard volledig lokaal/offline draait, werkt de app het makkelijkst met de gratis MongoDB Community Server op je eigen pc (daar heb je geen account of internet voor nodig). Hieronder staan beide opties, inclusief hoe je een gratis online MongoDB-account aanmaakt.
Optie A — Lokaal op je pc (aanrader voor offline gebruik, zonder account)
Download de gratis MongoDB Community Server van [mongodb.com/try/download/community](https://mongodb.com/try/download/community).
Start het installatiebestand en kies voor de Complete installatie.
Laat het vinkje staan bij "Install MongoDB as a Service". Daardoor draait de database vanzelf op de achtergrond zodra Windows opstart.
Optie B — Gratis MongoDB-account in de cloud (MongoDB Atlas)
Ga naar [mongodb.com/cloud/atlas/register](https://mongodb.com/cloud/atlas/register) en maak een gratis account aan (met je e-mailadres of Google-account).
Kies bij het aanmaken van een cluster voor het pakket M0 (Free) — dit is altijd gratis en er is geen creditcard nodig.
Kies een serverlocatie in Europa (bijvoorbeeld Frankfurt of België) en klik op Create Deployment.
Maak een database-gebruiker aan (onthoud de gebruikersnaam en het wachtwoord) en kopieer bij Connect → Drivers de connection string als de app daar om vraagt.
Stap 2: Spoorbouwer installeren
Dubbelklik op het installatiebestand Spoorbouwer Setup 0.1.0.exe.
Krijg je een blauwe melding van Windows SmartScreen ("Windows heeft uw pc beschermd")? Dat is normaal omdat de installer geen commerciële handtekening heeft. Klik op Meer info en daarna op Toch uitvoeren.
Kies eventueel de installatiemap en rond de installatie af. Er verschijnt een amberkleurig wissel-icoon op je bureaublad en in het Startmenu.
Stap 3: Optioneel — USB-driver voor kloon-boards
Gebruik je een originele Arduino Uno of Mega? Dan kun je deze stap overslaan. Heb je een kloon-board met een CH340- of CP210x-chip, installeer dan eenmalig de bijbehorende USB-driver zodat Windows de COM-poort herkent.
Stap 4: Starten & controleren
Open Spoorbouwer via het icoon op je bureaublad.
Bij het opstarten verschijnt de Startcontrole (Systeemcheck). Controleer of alle onderdelen op groen staan (lokale service, MongoDB, Arduino CLI en COM-poort).
Sluit je Arduino aan via USB, klik naast Poort op ververs en kies de juiste COM-poort. (Tip: sluit de Arduino IDE of Serial Monitor als die openstaan, anders is de poort bezet.)
