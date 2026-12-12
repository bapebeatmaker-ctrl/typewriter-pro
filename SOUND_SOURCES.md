# Sound assets and licenses

The built-in sound selector uses real recordings, not synthesized tones. Recordings are downloaded from Wikimedia Commons during the Windows build and packed into the EXE. Profile 06 intentionally uses the IBM M2 recording as a retro-computer keyboard sound with a classic Macintosh-era character; the original Macintosh recording is not required. If Wikimedia rate-limits any download, the build reuses an available real keyboard recording for missing slots.

1. Cherry MX Blue recording — Xaqaii — CC BY-SA 4.0
   https://commons.wikimedia.org/wiki/File:Cherry_mx_blue_sound_for_ncherry_company_gmbh.wav
2. Cherry MX Red recording — Xaqaii — CC BY-SA 4.0
   https://commons.wikimedia.org/wiki/File:Cherry_Mx_reds_sound_for_cherry_gmbh_wikipedia_page.wav
3. IBM M2 / Model M keyboard — Anonimski — CC0 1.0
   https://commons.wikimedia.org/wiki/File:IBM_M2_sound.ogg
4. IBM Model M keyboard — Cpuwhiz13 — public domain dedication
   https://commons.wikimedia.org/wiki/File:Modelm.ogg
5. Pop It fidget toy popping — tapochqa (Freesound), distributed on Pixabay under the Pixabay Content License.
   https://pixabay.com/sound-effects/film-special-effects-pop-it-popping-94392/
   https://commons.wikimedia.org/wiki/File:Laptop_keyboard.ogg
7. Typing fast — stephan — public domain dedication
   https://commons.wikimedia.org/wiki/File:Typing_fast.ogg
8. Typing medium speed — teto_yasha — public domain dedication
   https://commons.wikimedia.org/wiki/File:Typing_medium_speed.ogg
9. Typing hunt and peck — teto_yasha — public domain dedication
   https://commons.wikimedia.org/wiki/File:Typing_hunt_and_peck.ogg
10. Smith-Corona Prestige Auto 12 electric typewriter — lonemonk — CC BY 3.0
    https://commons.wikimedia.org/wiki/File:Smith-Corona_Prestige_Auto_12_typing.ogg


Note: the ten currently bundled recordings are real physical-keyboard/typewriter recordings. They are not represented as official Apple iOS or Google Gboard system sound files.


Build validation checks the SHA-256 hash of all ten bundled recordings and fails if any two files are identical or a required download is unavailable. No profile is silently replaced with another recording.
