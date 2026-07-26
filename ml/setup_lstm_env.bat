@echo off
echo ========================================
echo NovaSRE LSTM Environment Setup (Windows)
echo ========================================

REM Always run from the directory containing this script (ml/)
cd /d "%~dp0"

REM Deactivate any active venv
call deactivate 2>nul

REM Remove old broken venv
echo Removing old lstm_env...
rmdir /s /q lstm_env 2>nul

REM Create fresh venv
echo Creating fresh virtual environment...
python -m venv lstm_env

REM Activate it
call lstm_env\Scripts\activate.bat

REM Upgrade pip
python -m pip install --upgrade pip

REM Install PyTorch CPU (no CUDA needed, works on Windows without DLLs)
echo Installing PyTorch CPU...
pip install torch==2.2.0 --index-url https://download.pytorch.org/whl/cpu

REM Install all other ML deps
echo Installing ML dependencies...
pip install scikit-learn==1.4.0
pip install mlflow==2.10.0
pip install pandas==2.1.0
pip install numpy==1.26.0
pip install joblib==1.3.0
pip install matplotlib==3.8.0
pip install seaborn==0.13.0

REM Install API deps
echo Installing API dependencies...
pip install fastapi==0.109.0
pip install uvicorn==0.27.0
pip install pydantic==2.5.0
pip install python-dotenv==1.0.0
pip install httpx==0.26.0
pip install requests==2.31.0
pip install prometheus-api-client==0.5.3

REM Verify PyTorch works
echo Verifying PyTorch...
python -c "import torch; print('PyTorch version:', torch.__version__); print('CPU works:', torch.ones(3,3).sum())"

echo ========================================
echo Setup complete! Now run:
echo   lstm_env\Scripts\activate
echo   python models/lstm/train.py
echo ========================================
pause
