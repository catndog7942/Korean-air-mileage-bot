import sys
import os

# 현재 이 스크립트를 실행하고 있는 파이썬 실행 파일의 전체 경로를 가져옵니다.
python_executable = sys.executable

# 'python -m playwright install' 명령어를 만듭니다.
# 이렇게 하면 현재 환경의 playwright에 정확히 설치됩니다.
command = f'"{python_executable}" -m playwright install'

print("="*60)
print(f"현재 파이썬 환경에 Playwright 브라우저를 설치합니다.")
print(f"실행 명령어: {command}")
print("="*60)

# 명령어 실행
os.system(command)

print("\n\n설치가 완료되었습니다.")
print("이제 checker.py를 다시 실행해 보세요.")