# Sound assets and licenses

The built-in sound selector uses real keyboard recordings. Recordings are downloaded during the Windows build and packed into the EXE. Profile 05 uses a soft laptop-keyboard typing sound from SFXMint (CC0 1.0; direct MP3 download, no page scraping). Profile 06 remains a separate laptop keyboard recording. The build stops if any required sound is unavailable; it never silently duplicates another profile.

1. Cherry MX Blue recording — Xaqaii — CC BY-SA 4.0
   https://commons.wikimedia.org/wiki/File:Cherry_mx_blue_sound_for_ncherry_company_gmbh.wav
2. Cherry MX Red recording — Xaqaii — CC BY-SA 4.0
   https://commons.wikimedia.org/wiki/File:Cherry_Mx_reds_sound_for_cherry_gmbh_wikipedia_page.wav
3. IBM M2 / Model M keyboard — Anonimski — CC0 1.0
   https://commons.wikimedia.org/wiki/File:IBM_M2_sound.ogg
4. IBM Model M keyboard — Cpuwhiz13 — public domain dedication
   https://commons.wikimedia.org/wiki/File:Modelm.ogg
5. Soft laptop keyboard typing — SFXMint — CC0 1.0 (AI-generated sound effect; commercial use permitted under the stated CC0 license).
   https://sfxmint.com/sounds/office-keyboard-71
   Direct MP3: https://sfxmint.com/dl/office-keyboard-71.mp3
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
