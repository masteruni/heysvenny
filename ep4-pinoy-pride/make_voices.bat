@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo  heysvenny - Pinoy Pride voice maker
echo  Gumagawa ng 19 voice files... (mga 1 minuto)
echo.
python -c "import edge_tts" >nul 2>&1
if errorlevel 1 goto noedge
if not exist voices mkdir voices

echo  [ 1/19] NARRATOR
python -m edge_tts --voice fil-PH-BlessicaNeural --rate=+0%% --pitch=+0Hz --text "Isang beses lang kumain ng adobo... Pinoy Pride na agad? Hulaan mo kung sino ang tama." --write-media "voices\00_narrator.mp3"
echo  [ 2/19] NARRATOR
python -m edge_tts --voice fil-PH-BlessicaNeural --rate=+0%% --pitch=+0Hz --text "Meet Bida... at si Kapit." --write-media "voices\01_narrator.mp3"
echo  [ 3/19] BIDA
python -m edge_tts --voice fil-PH-AngeloNeural --rate=+5%% --pitch=+0Hz --text "Uy! Proud Pinoy ako, kahit sa maliliit na bagay." --write-media "voices\02_bida.mp3"
echo  [ 4/19] KAPIT
python -m edge_tts --voice en-PH-JamesNeural --rate=+12%% --pitch=+3Hz --text "Oh my gosh, basta may Pinoy blood, Pinoy Pride agad! Like, atin 'yan!" --write-media "voices\03_kapit.mp3"
echo  [ 5/19] NARRATOR
python -m edge_tts --voice fil-PH-BlessicaNeural --rate=+0%% --pitch=+0Hz --text "Round one. Isang Hollywood star na may lolo sa tuhod na Pinoy, nanalo ng award." --write-media "voices\04_narrator.mp3"
echo  [ 6/19] KAPIT
python -m edge_tts --voice en-PH-JamesNeural --rate=+12%% --pitch=+3Hz --text "Pinoy Pride! Share niyo na, guys! Atin 'yan!" --write-media "voices\05_kapit.mp3"
echo  [ 7/19] BIDA
python -m edge_tts --voice fil-PH-AngeloNeural --rate=+5%% --pitch=+0Hz --text "Congrats sa kanya! Pero alam mo, ang galing din ng mga OPM artists natin dito." --write-media "voices\06_bida.mp3"
echo  [ 8/19] NARRATOR
python -m edge_tts --voice fil-PH-BlessicaNeural --rate=+0%% --pitch=+0Hz --text "Round two. Sa isang interview, sabi niya: I've never been to the Philippines." --write-media "voices\07_narrator.mp3"
echo  [ 9/19] KAPIT
python -m edge_tts --voice en-PH-JamesNeural --rate=+12%% --pitch=+3Hz --text "What?! Traydor! Unfollow na! Hindi na siya Pinoy!" --write-media "voices\08_kapit.mp3"
echo  [10/19] BIDA
python -m edge_tts --voice fil-PH-AngeloNeural --rate=+5%% --pitch=+0Hz --text "Okay lang 'yun! I-invite natin siya. Kain tayo ng sinigang!" --write-media "voices\09_bida.mp3"
echo  [11/19] NARRATOR
python -m edge_tts --voice fil-PH-BlessicaNeural --rate=+0%% --pitch=+0Hz --text "Round three. Isang teacher sa barangay, gumawa ng libreng library mula sa donated books. Walang nag-post." --write-media "voices\10_narrator.mp3"
echo  [12/19] KAPIT
python -m edge_tts --voice en-PH-JamesNeural --rate=+12%% --pitch=+3Hz --text "Huh? Sino 'yan? Hindi naman viral..." --write-media "voices\11_kapit.mp3"
echo  [13/19] BIDA
python -m edge_tts --voice fil-PH-AngeloNeural --rate=+5%% --pitch=+0Hz --text "Siya. Siya ang tunay na Pinoy Pride. Nandito lang pala." --write-media "voices\12_bida.mp3"
echo  [14/19] NARRATOR
python -m edge_tts --voice fil-PH-BlessicaNeural --rate=+0%% --pitch=+0Hz --text "So, ano ang pinagkaiba? Ang Pinoy Pride, hindi lang kapag sikat na sa abroad. Minsan, nasa kanto lang natin." --write-media "voices\13_narrator.mp3"
echo  [15/19] KAPIT
python -m edge_tts --voice en-PH-JamesNeural --rate=+12%% --pitch=+3Hz --text "Ahh... so pwede pala akong proud... kahit hindi viral." --write-media "voices\14_kapit.mp3"
echo  [16/19] NARRATOR
python -m edge_tts --voice fil-PH-BlessicaNeural --rate=+0%% --pitch=+0Hz --text "Kasi ang tunay na Pinoy Pride, hindi lang sinasabi..." --write-media "voices\15_narrator.mp3"
echo  [17/19] BIDA
python -m edge_tts --voice fil-PH-AngeloNeural --rate=+5%% --pitch=+0Hz --text "Ginagawa!" --write-media "voices\16_bida.mp3"
echo  [18/19] KAPIT
python -m edge_tts --voice en-PH-JamesNeural --rate=+12%% --pitch=+3Hz --text "Ginagawa!" --write-media "voices\17_kapit.mp3"
echo  [19/19] NARRATOR
python -m edge_tts --voice fil-PH-BlessicaNeural --rate=+0%% --pitch=+0Hz --text "Ikaw, sino ang Pinoy Pride sa buhay mo? Comment mo!" --write-media "voices\18_narrator.mp3"

echo.
echo  TAPOS NA! Buksan ang "voices" folder, i-zip ang lahat ng MP3, at i-send kay Claude.
start "" voices
pause
exit /b

:noedge
echo.
echo  Hindi pa naka-install ang edge-tts.
echo  1. I-install ang Python mula sa python.org (i-check ang "Add python.exe to PATH")
echo  2. Buksan ang Command Prompt at i-type:  python -m pip install edge-tts
echo  3. I-double-click ulit ang file na ito.
pause
