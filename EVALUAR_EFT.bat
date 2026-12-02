@echo off
cd /d "%~dp0"
python pruebas\test_eft.py
if errorlevel 1 goto error
python pruebas\test_ep3.py
if errorlevel 1 goto error
python pruebas\run_evidencia_eft.py --sin-llm
if errorlevel 1 goto error
echo Pruebas EFT aprobadas. Evidencia en pruebas\evidencia\eft.
echo Abre INICIAR_EFT.bat para consultar el dashboard y filtra el lote indicado.
pause
exit /b 0
:error
echo Una comprobacion no paso. Revisa la salida anterior.
pause
exit /b 1
