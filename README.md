대한항공 마일리지 좌석 알림 봇
대한항공 웹사이트에서 원하는 노선 및 날짜의 마일리지 보너스 좌석이 예약 가능한 상태가 되면 텔레그램으로 알림을 보내주는 파이썬 스크립트입니다.

주요 기능
다수 노선 동시 확인: korean_air_config.yaml 파일에 원하는 여러 개의 노선과 날짜를 등록하여 한 번에 확인할 수 있습니다.

텔레그램 알림: 좌석이 발견되면 지정된 텔레그램 챗봇을 통해 즉시 알림을 받습니다.

봇 탐지 우회: undetected-chromedriver를 사용하여 웹사이트의 봇 탐지를 우회하려는 시도를 포함합니다.

자동 로그인: .env 파일에 저장된 계정 정보로 대한항공 웹사이트에 자동으로 로그인합니다.

사전 준비
Python 3.8 이상

Google Chrome 브라우저

텔레그램 계정 및 봇 (토큰 및 채팅 ID)

BotFather를 통해 봇을 생성하고 **토큰(Token)**을 받습니다.

생성한 봇에게 메시지를 보낸 후, @userinfobot 같은 봇을 통해 본인의 **채팅 ID(Chat ID)**를 확인합니다.

설치 및 설정 방법
프로젝트 파일 다운로드:
이 프로젝트의 모든 파일 (korean_air_checker.py, bot.py, korean_air_config.yaml 등)을 하나의 폴더에 다운로드합니다.

필요 라이브러리 설치:
터미널 또는 명령 프롬프트에서 아래 명령어를 실행하여 필요한 파이썬 라이브러리를 설치합니다.

pip install -r requirements.txt

환경 변수 설정:
.env.example 파일의 이름을 .env로 변경하고, 파일 안의 내용을 자신의 정보로 채웁니다.

# .env
KOREAN_AIR_ID="YOUR_KOREAN_AIR_ID"
KOREAN_AIR_PASSWORD="YOUR_KOREAN_AIR_PASSWORD"
TELEGRAM_TOKEN="YOUR_TELEGRAM_BOT_TOKEN"
TELEGRAM_CHAT_ID="YOUR_TELEGRAM_CHAT_ID"

검색 조건 설정:
korean_air_config.yaml 파일을 열고, 확인하고 싶은 항공편 정보를 searches 목록에 추가하거나 수정합니다.

origin/destination: IATA 공항 코드 (예: ICN, JFK, CDG)

departure_date: YYYY-MM-DD 형식

cabin_class: economy, prestige, first 중 하나

enabled: true로 설정된 항목만 확인합니다.

스크립트 실행
터미널에서 아래 명령어를 입력하여 스크립트를 실행합니다.

python korean_air_checker.py

스크립트는 korean_air_config.yaml에 설정된 주기에 따라 주기적으로 좌석을 확인하고, 변동 사항이 있으면 텔레그램으로 알림을 보냅니다.

⚠️ 매우 중요: 웹사이트 구조 변경
이 스크립트는 Selenium을 사용하여 웹 브라우저를 자동화하는 방식으로 작동합니다. 대한항공 웹사이트의 HTML 구조나 CSS 선택자(ID, class 등)가 변경되면 스크립트가 정상적으로 작동하지 않을 수 있습니다.

오류 발생 시: korean_air_checker.py 파일 내의 By.XPATH 또는 By.CSS_SELECTOR 부분을 직접 수정해야 합니다.

디버깅: Chrome 개발자 도구(F12)를 사용하여 변경된 웹페이지 요소의 새로운 선택자를 찾아 코드에 반영해야 합니다.