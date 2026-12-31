@echo off
setlocal
cd /d "%~dp0"

set "VCVARS=C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat"
if not exist "%VCVARS%" goto novcvars
call "%VCVARS%" >nul
if errorlevel 1 goto vcvarsfail

cl /nologo /std:c++17 /O2 /Oi /Ot /GL /arch:SSE2 /MT /GS- /GR- /EHs-c- /W4 /DWIN32_LEAN_AND_MEAN /DNOMINMAX /LD dh_perf.cpp /Fe:dh_perf.dll /link /NOLOGO /LTCG /OPT:REF /OPT:ICF /DEF:dh_perf.def /SUBSYSTEM:WINDOWS kernel32.lib user32.lib gdi32.lib
if errorlevel 1 goto buildfail

del /q dh_perf.obj dh_perf.exp dh_perf.lib 2>nul

python audit_dll.py dh_perf.dll
if errorlevel 1 goto auditfail

python sync_perf_dll_to_patcher.py
if errorlevel 1 goto syncfail

echo BUILD_OK
exit /b 0

:novcvars
echo ERROR: vcvars32.bat not found
exit /b 1
:vcvarsfail
echo ERROR: vcvars32.bat failed
exit /b 1
:buildfail
echo ERROR: Build failed
exit /b 1
:auditfail
echo ERROR: PE audit failed
exit /b 1
:syncfail
echo ERROR: Patcher DLL sync failed
exit /b 1
