# STAVA FX — TODO

## Acces rapid din System Tray

Interfața principală se deschide din iconița STAVA FX de lângă ceas. Prioritatea este să poți regla Bass și Treble în timp ce asculți, fără să deschizi STAVA Player sau setările Windows.

- [x] La un clic pe iconiță, afișează un panou compact cu knoburile Bass și Treble în stilul STAVA Player, valorile curente și un comutator pentru activarea efectelor.
- [x] Afișează ieșirea audio activă și permite alegerea între Global și Per Device. Indică clar ce dispozitive vor fi afectate înainte de schimbarea unui reglaj.
- [x] Oferă acces din panou la egalizatorul complet cu slidere, preamp și preseturi.
- [x] Aplică reglajele în timp real, fără întreruperi sau repornirea serviciului audio.
- [x] Salvează profilul global și profilurile individuale. Verifică restaurarea lor la schimbarea și reconectarea ieșirilor compatibile.
- [x] La închiderea panoului, păstrează iconița disponibilă. La ieșirea completă din aplicația tray, APO-ul trebuie să continue cu ultimele setări salvate.

Verificat la 48 kHz pe Samsung USB C și NVIDIA HDMI. Reconectarea a fost simulată în testul interfeței. Serviciul adaugă automat ieșirile de redare compatibile, inclusiv când panoul este închis.

## Verificări rămase

- [ ] Test fizic de deconectare și reconectare USB, inclusiv după repornirea calculatorului.
- [ ] Teste pe Bluetooth și la alte frecvențe de eșantionare.
- [x] Integrare în lista de efecte Realtek, cu păstrarea celor trei efecte existente și verificarea răspunsului prin loopback.
- [x] Detectare automată în fundal și aplicarea profilului global pe ieșirile noi.
- [x] Verificări la 48 kHz pe Samsung USB, Realtek, NVIDIA și trei ieșiri virtuale Nahimic.

## Apps

- [x] Listă de sesiuni Windows, profil per aplicație, EQ, Bass, Treble și On/Off.
- [x] Procesare simultană înainte de mixaj și revenire la profilul de bază la ieșirea din tray.
- [x] Test cu două procese la 48 kHz pe Samsung USB și identificare Chrome.
- [ ] Verificare cu Discord într-un apel real și cu mai multe fluxuri ale aceleiași aplicații.
- [ ] Coordonare cu STAVA Player pentru dezactivarea automată a efectelor locale.
