# Rapport d'incident INC-2024-031

**Date :** 14 mars 2024
**Équipement :** pompe centrifuge PC-200, repère P-104, station de transfert Nord
**Gravité :** moyenne — arrêt de production de 3 heures

## Description
À 06 h 40, le variateur de la pompe P-104 s'est mis en défaut avec le code E-07. L'opérateur a redémarré la pompe à deux reprises sans succès. Un bruit de « gravier » caractéristique de la cavitation a été signalé.

## Analyse des causes
Le filtre d'aspiration était colmaté à environ 70 % par des dépôts calcaires. La pression à l'aspiration était tombée à 0,2 bar, en dessous du NPSH requis. Le plan de maintenance ne prévoyait pas de nettoyage périodique du filtre.

## Actions correctives
1. Nettoyage du filtre d'aspiration et redémarrage à 09 h 45.
2. Ajout d'un nettoyage du filtre toutes les 250 heures dans le plan de maintenance.
3. Installation d'un capteur de pression différentielle sur le filtre avec alarme à 0,5 bar.

## Leçon retenue
Un défaut E-07 répété ne doit pas être acquitté par redémarrage successif : il faut d'abord contrôler le filtre et le niveau d'aspiration.
