import os
import time
import yaml
import logging
import pickle
import random
import ssl
import urllib3
from datetime import datetime

# Selenium 관련 라이브러리
from selenium_stealth import stealth
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException

# 기타 유용한 라이브러리
from webdriver_manager.chrome import ChromeDriverManager
from dotenv import load_dotenv
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

# 텔레그램 알림 함수 임포트
try:
    from bot import send_telegram_alert
except ImportError:
    def send_telegram_alert(title, message):
        logging.warning("bot.py를 찾을 수 없어 텔레그램 알림을 전송할 수 없습니다.")
        print(f"\n--- 알림 내용 ---\n제목: {title}\n내용: {message}\n-----------------")

# 1. 전역 설정
load_dotenv()
ssl._create_default_https_context = ssl._create_unverified_context
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
os.environ['WDM_SSL_VERIFY'] = '0'

LOG_FILE_NAME = "korean_air_checker.log"
COOKIE_FILE = "korean_air_cookies.pkl"
CONFIG_FILE = "korean_air_config.yaml"
BASE_URL = "https://www.koreanair.com"
DEFAULT_TIMEOUT = 15
RETRY_ATTEMPTS = 2

# 2. 로깅 설정
def setup_logging():
    """스크립트의 로깅 시스템을 설정합니다."""
    for handler in logging.root.handlers[:]:
        logging.root.removeHandler(handler)
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - [%(funcName)s:%(lineno)d] - %(message)s',  
        handlers=[
            logging.FileHandler(LOG_FILE_NAME, encoding='utf-8', mode='a'),
            logging.StreamHandler()
        ]
    )
    logging.getLogger("selenium").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("webdriver_manager").setLevel(logging.WARNING)

# 3. 헬퍼 함수
def random_delay(min_seconds=1.5, max_seconds=3.0):
    """지정된 범위 내에서 랜덤한 시간 동안 실행을 지연시킵니다."""
    time.sleep(random.uniform(min_seconds, max_seconds))

def init_driver() -> webdriver.Chrome:
    """웹 드라이버를 초기화합니다. (기존 코드 + selenium-stealth만 추가)"""
    logging.info("selenium-stealth 적용된 웹 드라이버 초기화를 시작합니다.")
    
    options = webdriver.ChromeOptions()
    
    # 기존 코드와 동일한 옵션들만 사용
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36")
    
    # 기존 코드와 동일한 실험적 옵션들
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)

    try:
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)
        
        # 기존 코드와 동일한 JavaScript 설정
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
        # selenium-stealth 추가 (유일한 새로운 기능)
        stealth(driver,
                languages=["ko-KR", "ko"],
                vendor="Google Inc.",
                platform="Win32",
                webgl_vendor="Intel Inc.",
                renderer="Intel Iris OpenGL Engine",
                fix_hairline=False,  # True → False로 변경
                )
        
        # 기존 코드와 동일한 타임아웃 설정
        driver.set_page_load_timeout(40)
        
        logging.info("selenium-stealth 드라이버 초기화 완료")
        return driver
        
    except Exception as e:
        logging.error(f"드라이버 초기화 실패: {e}")
        raise

def human_like_typing(element, text, typing_delay_range=(0.05, 0.15)):
    """사람처럼 자연스럽게 타이핑하는 함수"""
    for char in text:
        element.send_keys(char)
        time.sleep(random.uniform(*typing_delay_range))

def human_like_click(driver, element):
    """사람처럼 자연스럽게 클릭하는 함수"""
    try:
        # 요소가 화면에 보이도록 스크롤
        driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", element)
        random_delay(0.3, 0.7)
        
        # ActionChains를 사용한 자연스러운 클릭
        ActionChains(driver).move_to_element(element).pause(random.uniform(0.1, 0.3)).click().perform()
    except Exception as e:
        logging.warning(f"ActionChains 클릭 실패, JavaScript 클릭 시도: {e}")
        driver.execute_script("arguments[0].click();", element)

def expand_shadow_element(driver, element):
    """섀도우 DOM을 확장하여 내부 요소에 접근 가능하게 합니다."""
    return driver.execute_script('return arguments[0].shadowRoot', element)

def find_element_with_retry(driver, by, value, condition, timeout=10, max_retries=3):
    """요소를 찾을 때까지 재시도하는 함수"""
    for attempt in range(max_retries):
        try:
            wait = WebDriverWait(driver, timeout)
            element = wait.until(condition((by, value)))
            return element
        except TimeoutException:
            if attempt < max_retries - 1:
                logging.debug(f"요소 찾기 재시도 {attempt + 1}/{max_retries}: {value}")
                random_delay(1, 2)
            else:
                raise
    return None
    """섀도우 DOM을 확장하여 내부 요소에 접근 가능하게 합니다."""
    return driver.execute_script('return arguments[0].shadowRoot', element)

def handle_cookie_popup(driver: webdriver.Chrome):
    """섀도우 DOM을 고려하여 쿠키 동의 팝업을 처리합니다."""
    logging.info("쿠키 동의 팝업 확인을 시작합니다.")
    try:
        wait = WebDriverWait(driver, 15)
        
        # 1. 섀도우 DOM의 호스트가 되는 메인 커스텀 태그를 찾습니다.
        shadow_host_selector = "kc-global-cookie-banner"
        shadow_host = wait.until(EC.presence_of_element_located((By.TAG_NAME, shadow_host_selector)))
        logging.info(f"'{shadow_host_selector}' (섀도우 호스트)를 찾았습니다.")
        
        # 2. 섀도우 DOM 내부로 진입합니다.
        shadow_root = expand_shadow_element(driver, shadow_host)
        
        # 3. 섀도우 DOM 내부에서 '동의' 버튼을 찾습니다.
        agree_button_selector = "button.button.-rounded.-confirm"
        agree_button = WebDriverWait(shadow_root, 5).until(EC.presence_of_element_located((By.CSS_SELECTOR, agree_button_selector)))
        logging.info(f"'{agree_button_selector}' (동의 버튼)을 찾았습니다.")
        
        # 4. JavaScript로 버튼을 클릭합니다.
        driver.execute_script("arguments[0].click();", agree_button)
        
        logging.info("✅ 쿠키 동의 버튼을 성공적으로 클릭했습니다.")
        random_delay(2, 3)
        return True

    except TimeoutException:
        logging.info("쿠키 팝업이 발견되지 않았습니다. 이미 처리되었을 수 있습니다.")
        return True
    except Exception as e:
        logging.error(f"❌ 쿠키 팝업 처리 중 오류: {e}")
        driver.save_screenshot(f"debug_cookie_error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
        return False

def save_cookies(driver: webdriver.Chrome):
    """현재 세션의 쿠키를 저장합니다."""
    try:
        with open(COOKIE_FILE, 'wb') as f:
            pickle.dump(driver.get_cookies(), f)
        logging.info(f"로그인 세션 쿠키를 '{COOKIE_FILE}'에 저장했습니다.")
    except Exception as e:
        logging.error(f"쿠키 저장 실패: {e}")

def load_cookies(driver: webdriver.Chrome) -> bool:
    """저장된 쿠키를 로드하여 세션을 복원합니다."""
    if not os.path.exists(COOKIE_FILE):
        logging.info("저장된 쿠키 파일이 없습니다.")
        return False
    
    try:
        logging.info("메인 페이지로 이동 중...")
        driver.get(f"{BASE_URL}/kr/ko")
        random_delay(3, 5)
        
        handle_cookie_popup(driver)
        
        with open(COOKIE_FILE, 'rb') as f:
            cookies = pickle.load(f)
        
        for cookie in cookies:
            try:
                driver.add_cookie(cookie)
            except Exception as e:
                logging.debug(f"쿠키 추가 실패 (무시됨): {e}")
        
        logging.info("페이지 새로고침 중...")
        driver.refresh()
        random_delay(3, 5)
        
        if is_logged_in(driver):
            logging.info("✅ 쿠키를 통해 세션 복원에 성공했습니다.")
            return True
        else:
            logging.warning("쿠키 세션이 만료되었습니다.")
            return False
            
    except Exception as e:
        logging.error(f"쿠키 로드 중 오류: {e}")
        return False

def is_logged_in(driver: webdriver.Chrome) -> bool:
    """로그인 상태 확인 함수"""
    try:
        current_url = driver.current_url
        logging.debug(f"현재 URL 확인: {current_url}")
        
        # 로그인 페이지가 아니면 성공으로 간주
        if "/login" not in current_url:
            logging.info(f"로그인 성공 - URL: {current_url}")
            return True
            
        return False
    except Exception as e:
        logging.error(f"로그인 상태 확인 중 오류: {e}")
        return False

@retry(
    stop=stop_after_attempt(RETRY_ATTEMPTS),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(WebDriverException),
    reraise=True
)
def do_korean_air_login(driver: webdriver.Chrome, user_id: str, password: str) -> bool:
    """대한항공 로그인 함수"""
    logging.info(f"대한항공 로그인을 시도합니다. (ID: {user_id})")
    
    try:
        login_url = "https://www.koreanair.com/login?returnUrl=%2F"
        logging.info(f"로그인 페이지로 이동: {login_url}")
        driver.get(login_url)
        random_delay(5, 8)  # 페이지 로딩 대기 시간 증가

        handle_cookie_popup(driver)
        
        wait = WebDriverWait(driver, DEFAULT_TIMEOUT)
        
        # 로그인 페이지 로드 확인
        try:
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "form, .login, input")))
            logging.info("로그인 페이지 로드 확인됨")
        except TimeoutException:
            logging.warning("로그인 페이지 로드 확인 실패, 계속 진행")
        
        random_delay(2, 3)
        
        # ID와 PW 입력창 찾기
        logging.info("ID/PW 입력창을 찾는 중...")
        
        # 더 다양한 선택자 시도
        id_selectors = [
            'ke-text-input[formcontrolname="userId"] input',
            'input[name="userId"]',
            'input[formcontrolname="userId"]',
            '#userId',
            'input[type="text"]'
        ]
        
        pw_selectors = [
            'ke-password-input[formcontrolname="password"] input',
            'input[name="password"]', 
            'input[formcontrolname="password"]',
            '#password',
            'input[type="password"]'
        ]
        
        id_field = None
        pw_field = None
        
        # ID 필드 찾기
        for selector in id_selectors:
            try:
                id_field = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, selector)))
                logging.info(f"ID 필드 발견: {selector}")
                break
            except TimeoutException:
                continue
        
        # PW 필드 찾기  
        for selector in pw_selectors:
            try:
                pw_field = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, selector)))
                logging.info(f"PW 필드 발견: {selector}")
                break
            except TimeoutException:
                continue
        
        if not id_field or not pw_field:
            logging.error("ID 또는 PW 입력 필드를 찾을 수 없습니다.")
            driver.save_screenshot(f"debug_login_fields_error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
            return False

        # ID 입력
        try:
            ActionChains(driver).move_to_element(id_field).click().perform()
            random_delay(0.5, 1.0)
            id_field.clear()
            random_delay(0.5, 1.0)
            human_like_typing(id_field, user_id)
            logging.info(f"ID 입력 완료: {user_id}")
        except Exception as e:
            logging.error(f"ID 입력 중 오류: {e}")
            driver.save_screenshot(f"debug_id_input_error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
            return False

        random_delay(1.0, 2.0)

        # PW 입력
        try:
            ActionChains(driver).move_to_element(pw_field).click().perform()
            random_delay(0.5, 1.0)
            pw_field.clear()
            random_delay(0.5, 1.0)
            human_like_typing(pw_field, password)
            logging.info("비밀번호 입력 완료")
        except Exception as e:
            logging.error(f"비밀번호 입력 중 오류: {e}")
            driver.save_screenshot(f"debug_pw_input_error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
            return False

        random_delay(2.0, 3.0)

        # 로그인 버튼 찾기 및 클릭
        login_button_selectors = [
            "button.login__submit-act",
            "button[data-click-name='Log-in']",
            "button[type='submit']",
            "//button[contains(text(), '로그인')]",
            ".login-button",
            "input[type='submit']"
        ]

        login_clicked = False
        for selector in login_button_selectors:
            try:
                if selector.startswith("//"):
                    login_button = wait.until(EC.element_to_be_clickable((By.XPATH, selector)))
                else:
                    login_button = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, selector)))
                
                logging.info(f"로그인 버튼 발견: {selector}")
                human_like_click(driver, login_button)
                login_clicked = True
                break
            except TimeoutException:
                continue
            except Exception as e:
                logging.warning(f"로그인 버튼 클릭 실패: {e}, JavaScript 클릭 시도")
                try:
                    driver.execute_script("arguments[0].click();", login_button)
                    login_clicked = True
                    break
                except:
                    continue

        if not login_clicked:
            logging.error("로그인 버튼을 찾을 수 없습니다.")
            driver.save_screenshot(f"debug_login_btn_error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
            return False

        logging.info("로그인 정보 제출 완료. 결과 대기 중...")
        random_delay(5.0, 8.0)

        # 로그인 성공 확인
        max_attempts = 5
        for attempt in range(max_attempts):
            if is_logged_in(driver):
                logging.info("✅ 로그인에 성공했습니다.")
                save_cookies(driver)
                return True
            
            logging.info(f"로그인 확인 시도 {attempt + 1}/{max_attempts}")
            random_delay(3, 5)
        
        # 로그인 실패
        current_url = driver.current_url
        logging.error(f"로그인 실패. 현재 URL: {current_url}")
        driver.save_screenshot(f"debug_login_failed_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
        return False

    except Exception as e:
        logging.error(f"로그인 과정 중 오류 발생: {e}", exc_info=True)
        driver.save_screenshot(f"debug_login_error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
        return False

def check_seat_availability(driver: webdriver.Chrome, search_info: dict) -> bool:
    """설정된 정보에 따라 마일리지 좌석을 검색하고 결과를 반환합니다."""
    desc = search_info['description']
    origin = search_info['origin']
    dest = search_info['destination']
    dep_date_str = search_info['departure_date']
    cabin = search_info['cabin_class']
    trip_type = search_info.get('trip_type', 'OW')  # 편도를 기본값으로 설정
    
    logging.info(f"--- '{desc}' 검색 시작 ---")
    logging.info(f"여행 타입: {'왕복' if trip_type == 'RT' else '편도'}")
    
    try:
        driver.get(f"{BASE_URL}/kr/ko")
        wait = WebDriverWait(driver, DEFAULT_TIMEOUT)
        
        # 빠른 예매 위젯이 로드될 때까지 대기
        wait.until(EC.visibility_of_element_located((By.ID, "main-booking-widget")))
        random_delay(2, 3)
        
        # 마일리지 예매 탭 선택
        mileage_tab = wait.until(EC.element_to_be_clickable((By.ID, "tabBonusTrip")))
        human_like_click(driver, mileage_tab)
        random_delay(2, 3)
        
        # 여행 타입 선택 (기본값이 왕복이므로 편도일 경우에만 클릭)
        if trip_type == 'OW':
            logging.info("편도 여행 타입으로 변경")
            try:
                # 편도 라디오 버튼 선택
                ow_selectors = [
                    "input[name='tripType'][value='OW']",
                    "input[value='OW'][data-click-name*='One way']", 
                    "//input[@name='tripType' and @value='OW']",
                    "//label[contains(text(), '편도')]/preceding-sibling::input",
                    "//label[contains(text(), '편도')]"
                ]
                
                ow_selected = False
                for selector in ow_selectors:
                    try:
                        if selector.startswith("//"):
                            element = wait.until(EC.element_to_be_clickable((By.XPATH, selector)))
                        else:
                            element = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, selector)))
                        
                        # 라디오 버튼이나 레이블 클릭
                        if element.tag_name.lower() == 'input':
                            driver.execute_script("arguments[0].click();", element)
                        else:
                            human_like_click(driver, element)
                            
                        logging.info("편도 여행 타입 선택됨")
                        ow_selected = True
                        break
                    except (TimeoutException, NoSuchElementException):
                        continue
                
                if not ow_selected:
                    logging.warning("편도 선택 실패, 기본값(왕복)으로 진행")
                    
                random_delay(1, 2)  # 여행 타입 선택 후 잠시 대기
                
            except Exception as e:
                logging.warning(f"편도 여행 타입 선택 중 오류: {e}")
        else:
            logging.info("왕복 여행 (기본값 유지)")
        
        # 출발지 선택
        logging.info(f"출발지 선택: {origin}")
        departure_btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button.quickbookings__location.-from")))
        human_like_click(driver, departure_btn)
        random_delay(1, 2)

        # 공항 검색 입력창에 출발지 입력
        airport_input = wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, "input.auto-search__text")))
        airport_input.clear()
        human_like_typing(airport_input, origin)
        random_delay(2, 3)
 
        # 검색 결과가 나타날 때까지 대기 후 첫 번째 결과 선택
        search_results = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "#combobox-list li:first-child")))
        human_like_click(driver, search_results)
        random_delay(1, 2)

        # 도착지 선택
        logging.info(f"도착지 선택: {dest}")
        destination_btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button.quickbookings__location.-to")))
        human_like_click(driver, destination_btn)
        random_delay(1, 2)
 
        # 도착지 입력
        airport_input = wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, "input.auto-search__text")))
        airport_input.clear()
        human_like_typing(airport_input, dest)
        random_delay(2, 3)
 
        # 검색 결과 선택
        search_results = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "#combobox-list li:first-child")))
        human_like_click(driver, search_results)
        random_delay(1, 2)
         
        # 날짜 선택
        logging.info(f"날짜 선택: {dep_date_str}")
        date_btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button.quickbookings__datepicker")))
        human_like_click(driver, date_btn)
        random_delay(3, 4)
        
        # 달력 팝업이 완전히 로드될 때까지 대기
        wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, ".datepicker__contents, .dialog__contents")))
        random_delay(2, 3)
        
        # 출발 날짜 파싱
        from datetime import datetime
        target_date = datetime.strptime(dep_date_str, '%Y-%m-%d')
        target_year = target_date.year
        target_month = target_date.month
        target_day = target_date.day
        
        # 현재 표시된 월 확인 및 목표 월까지 이동
        month_found = False
        max_navigation_attempts = 12  # 최대 12개월 탐색
        
        for attempt in range(max_navigation_attempts):
            try:
                # 목표 월이 현재 화면에 있는지 확인
                month_element = driver.find_element(By.ID, f"month{target_year}{target_month:02d}")
                if month_element.is_displayed():
                    month_found = True
                    logging.info(f"목표 월 찾음: {target_year}년 {target_month}월")
                    break
            except NoSuchElementException:
                pass
            
            # 목표 월을 찾지 못했으면 다음 달로 이동
            try:
                next_btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button.datepicker__next")))
                human_like_click(driver, next_btn)
                logging.info(f"다음 달로 이동 중... (시도 {attempt + 1}/{max_navigation_attempts})")
                random_delay(2, 3)
            except (TimeoutException, NoSuchElementException):
                logging.warning("다음 달 버튼을 찾을 수 없음")
                break
        
        if month_found:
            # 해당 월에서 날짜 클릭
            try:
                # 여러 날짜 셀렉터 시도
                date_selectors = [
                    f"//div[@id='month{target_year}{target_month:02d}']//td[contains(@class, 'datepicker__td') and contains(@class, '-available') and not(contains(@class, '-unavailable'))]//span[text()='{target_day}']/..",
                    f"//div[@id='month{target_year}{target_month:02d}']//td[@role='button' and contains(@class, '-available')]//span[text()='{target_day}']/..",
                    f"//div[@id='month{target_year}{target_month:02d}']//span[text()='{target_day}']/parent::td[contains(@class, '-available')]",
                ]
                
                date_clicked = False
                for selector in date_selectors:
                    try:
                        date_cell = wait.until(EC.element_to_be_clickable((By.XPATH, selector)))
                        human_like_click(driver, date_cell)
                        logging.info(f"출발 날짜 선택됨: {target_year}-{target_month:02d}-{target_day:02d}")
                        date_clicked = True
                        break
                    except (TimeoutException, NoSuchElementException):
                        continue
                
                if not date_clicked:
                    logging.warning(f"날짜 {target_day}일 클릭 실패")
                    
                random_delay(2, 3)
                
                # 왕복일 경우 복귀 날짜도 선택
                if trip_type == 'RT':
                    return_date = search_info.get('return_date')
                    if return_date:
                        return_target_date = datetime.strptime(return_date, '%Y-%m-%d')
                        return_year = return_target_date.year
                        return_month = return_target_date.month
                        return_day = return_target_date.day
                        
                        # 복귀 날짜 클릭
                        return_selectors = [
                            f"//div[@id='month{return_year}{return_month:02d}']//td[contains(@class, 'datepicker__td') and contains(@class, '-available')]//span[text()='{return_day}']/..",
                            f"//div[@id='month{return_year}{return_month:02d}']//td[@role='button' and contains(@class, '-available')]//span[text()='{return_day}']/.."
                        ]
                        
                        for selector in return_selectors:
                            try:
                                return_date_cell = wait.until(EC.element_to_be_clickable((By.XPATH, selector)))
                                human_like_click(driver, return_date_cell)
                                logging.info(f"복귀 날짜 선택됨: {return_year}-{return_month:02d}-{return_day:02d}")
                                break
                            except (TimeoutException, NoSuchElementException):
                                continue
                        
                        random_delay(2, 3)
                
            except Exception as e:
                logging.warning(f"날짜 선택 실패: {e}")
        else:
            logging.error(f"목표 월을 찾을 수 없음: {target_year}년 {target_month}월")
        
        # 달력은 날짜 선택 후 자동으로 닫힘
        random_delay(2, 3)
        
        # 검색 버튼 클릭
        logging.info("항공편 검색 시작")
        search_btn = wait.until(EC.element_to_be_clickable((By.ID, "quickbookingOnSearch")))
        human_like_click(driver, search_btn)
        
        logging.info("검색 결과를 기다립니다...")
        # 결과 페이지 로딩 대기
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".search-result, .flight-list, .booking-result")))
        random_delay(3, 5)
        
        # 좌석 확인
        available_seats = driver.find_elements(By.CSS_SELECTOR, f"button:not([disabled])[class*='{cabin}'], .available[class*='{cabin}']")
        if available_seats:
            logging.info(f"✅ 좌석 발견! [{desc}]")
            return True
        else:
            logging.info(f"❌ 좌석 없음. [{desc}]")
            return False
            
    except Exception as e:
        logging.error(f"'{desc}' 검색 중 오류 발생: {e}", exc_info=True)
        driver.save_screenshot(f"debug_search_error_{desc.replace('/', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
        return False

def main():
    setup_logging()
    logging.info("="*55)
    logging.info("  selenium-stealth 대한항공 마일리지 좌석 확인 스크립트 시작")
    logging.info("="*55)
    
    try:
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        global_settings = config.get('global_settings', {})
        searches = config.get('searches', [])
    except Exception as e:
        logging.critical(f"설정 파일({CONFIG_FILE}) 로드 실패: {e}")
        return

    USER_ID = os.getenv("KOREAN_AIR_ID")
    USER_PASSWORD = os.getenv("KOREAN_AIR_PASSWORD")
    if not USER_ID or not USER_PASSWORD:
        logging.critical(".env 파일에 KOREAN_AIR_ID와 KOREAN_AIR_PASSWORD를 설정해주세요.")
        return

    driver = None
    try:
        driver = init_driver()
        
        # 먼저 기본 페이지 접속 테스트
        logging.info("기본 페이지 접속 테스트 중...")
        driver.get("https://www.koreanair.com/kr/ko")
        random_delay(5, 8)
        
        # 페이지 로드 확인
        if "koreanair" in driver.current_url.lower():
            logging.info("✅ 기본 페이지 접속 성공")
        else:
            logging.error("❌ 기본 페이지 접속 실패")
            driver.save_screenshot(f"debug_basic_access_failed_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
            return
        
        # 쿠키 로드 시도
        login_success = load_cookies(driver)
        if not login_success:
            logging.info("쿠키 로드 실패, 로그인 시도")
            login_success = do_korean_air_login(driver, USER_ID, USER_PASSWORD)

        if not login_success:
            logging.critical("로그인에 최종 실패하여 스크립트를 종료합니다.")
            return

        logging.info("로그인 성공! 검색 시작...")
        
        # 검색 루프
        while True:
            active_searches = [s for s in searches if s.get('enabled', True)]
            if not active_searches:
                logging.info("모든 검색 항목이 비활성화되어 종료합니다.")
                break
            
            for search_item in active_searches:
                try:
                    if check_seat_availability(driver, search_item):
                        # 좌석 발견 시 알림
                        title = "🎉 대한항공 마일리지 좌석 발견!"
                        message = f"항공편: {search_item['description']}\n"
                        message += f"경로: {search_item['origin']} → {search_item['destination']}\n"
                        message += f"날짜: {search_item['departure_date']}\n"
                        message += f"확인 시간: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
                        
                        send_telegram_alert(title, message)
                        logging.info(f"✅ 좌석 발견 알림 전송: {search_item['description']}")
                        
                        # 발견된 검색은 비활성화
                        search_item['enabled'] = False
                        
                except Exception as e:
                    logging.error(f"'{search_item['description']}' 확인 중 오류: {e}")

                # 검색 간 지연
                delay_range = global_settings.get('delay_between_searches_seconds', [15, 30])
                if len(delay_range) == 2:
                    delay_time = random.uniform(delay_range[0], delay_range[1])
                else:
                    delay_time = delay_range[0]
                
                logging.info(f"다음 검색까지 {delay_time:.1f}초 대기")
                time.sleep(delay_time)

            # 설정 파일 업데이트
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                yaml.dump(config, f, allow_unicode=True, sort_keys=False, indent=2)
            
            interval = global_settings.get('run_interval_minutes', 60)
            logging.info(f"다음 검색까지 {interval}분 대기합니다.")
            time.sleep(interval * 60)

    except KeyboardInterrupt:
        logging.info("스크립트가 사용자에 의해 중단되었습니다.")
    except Exception as e:
        logging.critical(f"메인 로직 실행 중 심각한 오류 발생: {e}", exc_info=True)
    finally:
        if driver:
            logging.info("브라우저를 종료합니다.")
            driver.quit()
        logging.info("="*55)
        logging.info("  스크립트 종료")
        logging.info("="*55)

if __name__ == "__main__":
    main()