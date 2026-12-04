# daily-dashboard-avatar

3D-Spielfiguren für das [daily-dashboard](https://github.com/JulienBeck/daily-dashboard): je
Körperbau ein GLB mit Skelett, Idle-Animation und allen Gegenständen des Katalogs, dazu ein Icon
je Gegenstand. Gebaut in Blender, ausgeliefert als eigenes nginx-Image. Die Stadt hinter der Figur
erzeugt das Dashboard selbst in three.js, sie braucht von hier nichts.

## Was hier liegt

| Pfad | Inhalt |
|---|---|
| `blender/build.py` | Blender-Skript: Grundkörper aus MPFB2 (MakeHuman) mit heroischen Proportionen und gemalter Haut, Kleidung als Schale über der Haut, Rüstung und Waffen als eigene Meshes am Skelett, Idle-Animation, Export, Icons |
| `build.sh` | baut beide Körper und die Icons, komprimiert die GLBs mit gltfpack, schreibt nach `public/` |
| `public/male.glb`, `public/female.glb` | die ausgelieferten Modelle (Meshopt-komprimiert, je gut 1 MB) |
| `public/icons/<id>.png` | ein Icon je Gegenstand, 128 px, transparenter Hintergrund |
| `Dockerfile`, `nginx.conf` | nginx auf Port 8080, liefert `public/` unter `/avatar/` aus, `/healthz` für die Probe |

Die gebauten Dateien sind eingecheckt: das Image braucht kein Blender, nur `public/`.

## Was das Dashboard erwartet

| Erwartung | Woran sie hängt |
|---|---|
| Objekte heißen `item_<id>` | `wardrobe.ts` blendet sie nach der Ausrüstung ein und aus |
| Teile `body`, `eyes`, `eyebrows`, `eyelashes`, `hair` | immer sichtbar; Helm und Kapuze sind über die Haare gebaut |
| Unterwäsche `undershirt`, `shorts` | gehört zum Grundkörper, kein Gegenstand; verschwindet unter Brust- bzw. Beinteil |
| Materialien `<id>.primary` / `<id>.secondary` | färbt das Dashboard zur Laufzeit aus dem Katalog |
| Animation `idle` | spielt in Schleife, steht bei reduzierter Bewegung |
| Animation `grip` | nur Fingerspuren; schließt die Hand, die eine Waffe hält |
| Meshopt-Kompression | `scene.ts` setzt den `MeshoptDecoder` |
| Material `Human.body` für die Haut, `Human.low-poly` für die Augen | `figure.ts` gibt jedem Material seinen gemalten Look |
| Alle Teile am selben Skelett mit derselben Ruhepose | `figure.ts` lässt sie sich ein Skelett teilen |

Ein neuer Gegenstand im Katalog braucht hier eine Bauanleitung in `Wardrobe.BUILDERS` und einen
neuen Lauf. Bis dahin zeigt das Dashboard für ihn weder Mesh noch Icon, alles andere geht weiter.

## Neu bauen

```sh
npm install
BLENDER=/pfad/zu/blender DASHBOARD=../daily-dashboard ./build.sh
```

| Variable | Vorgabe | Wofür |
|---|---|---|
| `BLENDER` | `blender` | Blender 5.2 LTS |
| `DASHBOARD` | `../daily-dashboard` | Checkout des Dashboards; `src/shared/avatar.ts` dort ist der Katalog |

Gebraucht werden Blender 5.2 LTS, die Extension MPFB2 und das Asset-Pack
„makehuman_system_assets“ (Haut, Augen, Haare), entpackt in MPFBs Benutzerdaten
(`extensions/.user/blender_org/mpfb/data` im Blender-Konfigurationsordner). In den
Voreinstellungen muss MPFB nicht eingeschaltet sein, das Skript schaltet es für seinen Lauf ein.
Ein Lauf dauert unter einer Minute: Blender backt je Körper die Schatten in die Haut, Cycles
rendert die Icons auf der CPU.

### Wie die Figur entsteht

- **Proportionen:** auf die Makros von MPFB kommen Targets (`MALE_STYLE`, `FEMALE_STYLE`):
  breite Schultern, große Hände und Unterarme, kantiger Kiefer beim Mann, große Augen und hohe
  Wangenknochen bei der Frau. Sie sitzen vor Rig und Assets, Knochen, Augen und Haare passen
  sich an.
- **Haut:** das Foto der MakeHuman-Haut wird mit einem Kuwahara-Filter zu Pinselstrichen,
  Umgebungsverdeckung wird auf die Figur gebacken und färbt Falten warm dunkel.
- **Rüstung:** Schulterstücke und Waffen sind größer als echt, Stiefel und Sabatons sind
  Querschnitte um den Fuß statt einer Schale über den Zehen.

## Ausliefern

Das Image baut `daily-dashboard-kube` aus diesem Repository, so wie die beiden Images des
Dashboards. Im Cluster leitet die nginx des Dashboards `/avatar/` an diesen Dienst weiter
(`AVATAR_UPSTREAM`). Für den Browser liegt damit alles unter derselben Adresse, also ohne CORS
und hinter derselben Basic Auth.

Lokal startet `docker compose up` im Dashboard dieses Image mit, wenn das Repository daneben liegt.

## Lizenzen

Der Code von MPFB steht unter GPL, seine Assets und die daraus erzeugten Modelle unter CC0.
