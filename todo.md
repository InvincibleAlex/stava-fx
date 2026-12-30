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
