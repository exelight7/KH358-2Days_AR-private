@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul
cd /d C:\Games\KH3582_AR\06_build\plugin
cl /nologo /LD /O2 /W3 /I..\testgame\sdk\include ..\..\tools\plugin\instant_text.c /Fe:instant_text.dll
