# korean_air_checker.py (대한항공 마일리지 좌석 예약 가능 체커 - 수정 버전)

import os
import time
import yaml
import logging
import pickle
import random
import re
import ssl
import urllib3
from datetime import datetime

# Selenium 관련 라이브러리
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException, ElementClickInterceptedException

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

# 1. 전역 설정 및 SSL 문제 해결
load_dotenv()

# SSL 검증 비활성화 (네트워크 문제 해결)
ssl._create_default_https_context = ssl._create_unverified_context
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
os.environ['WDM_SSL_VERIFY'] = '0'

LOG_FILE_NAME = "korean_air_checker.log"
COOKIE_FILE = "korean_air_cookies.pkl"
CONFIG_FILE = "korean_air_config.yaml"
BASE_URL = "https://www.koreanair.com"
DEFAULT_TIMEOUT = 20
RETRY_ATTEMPTS = 3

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
    # 불필요한 라이브러리 로그 레벨 조정
    logging.getLogger("selenium").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("webdriver_manager").setLevel(logging.WARNING)
    logging.getLogger("undetected_chromedriver").setLevel(logging.WARNING)

# 3. 헬퍼 함수
def random_delay(min_seconds=1.5, max_seconds=3.0):
    """지정된 범위 내에서 랜덤한 시간 동안 실행을 지연시킵니다."""
    delay = random.uniform(min_seconds, max_seconds)
    time.sleep(delay)

def human_like_click(driver, element):
    """사람처럼 요소를 스크롤하고 클릭합니다."""
    try:
        # 요소를 화면 중앙으로 스크롤
        driver.execute_script("arguments[0].scrollIntoView({block: 'center', behavior: 'smooth'});", element)
        random_delay(0.5, 1.0)
        # 일반 클릭 시도
        element.click()
    except ElementClickInterceptedException:
        logging.warning("다른 요소에 의해 클릭이 가려졌습니다. JavaScript 클릭을 시도합니다.")
        # 실패 시 JavaScript 강제 클릭
        driver.execute_script("arguments[0].click();", element)
    random_delay(0.5, 1.0)

def safe_find_and_click(driver, selectors, timeout=10, description=""):
    """여러 선택자를 시도하여 안전하게 요소를 찾고 조작합니다. (수정된 버전)"""
    wait = WebDriverWait(driver, timeout)
    
    for i, selector_info in enumerate(selectors):
        by_type = selector_info.get("by", By.CSS_SELECTOR)
        selector = selector_info.get("selector")
        method = selector_info.get("method", "click")  # click, js_click, send_keys
        
        try:
            logging.debug(f"{description} - 시도 {i+1}: {selector} (방법: {method})")
            
            element = None
            # 1. 조작 유형에 따라 최적의 대기 조건으로 변경
            if method == "click":
                # 일반 클릭은 '클릭 가능' 상태까지 대기
                element = wait.until(EC.element_to_be_clickable((by_type, selector)))
            else:
                # js_click, send_keys는 '요소 존재'만으로 충분하므로 더 안정적임
                element = wait.until(EC.presence_of_element_located((by_type, selector)))

            # 2. 실제 조작 수행
            if method == "send_keys":
                value = selector_info.get("value", "")
                element.clear()
                # 안정성을 위해 한 글자씩 입력
                for char in value:
                    element.send_keys(char)
                    random_delay(0.05, 0.1) # 각 글자 입력 후 아주 짧은 딜레이
            elif method == "js_click":
                driver.execute_script("arguments[0].click();", element)
            else: # "click"
                human_like_click(driver, element)
            
            logging.info(f"✅ {description} 성공: {selector}")
            return True
            
        except TimeoutException:
            logging.debug(f"{description} - 선택자 {i+1} 타임아웃: {selector}")
            continue
        except Exception as e:
            logging.debug(f"{description} - 선택자 {i+1} 오류: {e}")
            continue
    
    logging.error(f"❌ {description} - 모든 선택자 시도 실패")
    return False

def init_driver(use_uc=True) -> webdriver.Chrome:
    """업그레이드된 설정으로 웹 드라이버를 초기화합니다."""
    logging.info(f"웹 드라이버 초기화 시작 (undetected-chromedriver 사용: {use_uc})")
    
    if use_uc:
        try:
            import undetected_chromedriver as uc
            
            options = uc.ChromeOptions()
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
            options.add_argument("--disable-gpu")
            options.add_argument("--window-size=1920,1080")
            options.add_argument("--disable-blink-features=AutomationControlled")
            options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
            
            # SSL 관련 옵션 추가
            options.add_argument("--ignore-certificate-errors")
            options.add_argument("--ignore-ssl-errors")
            options.add_argument("--allow-running-insecure-content")
            options.add_argument("--disable-web-security")
            
            driver = uc.Chrome(options=options, version_main=None)
            logging.info("undetected-chromedriver를 사용하여 드라이버를 초기화했습니다.")
            
        except Exception as e:
            logging.error(f"undetected-chromedriver 초기화 실패: {e}")
            logging.info("일반 ChromeDriver로 대체합니다.")
            use_uc = False
    
    if not use_uc:
        options = webdriver.ChromeOptions()
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1920,1080")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        # SSL 관련 옵션 추가
        options.add_argument("--ignore-certificate-errors")
        options.add_argument("--ignore-ssl-errors")
        options.add_argument("--allow-running-insecure-content")
        options.add_argument("--disable-web-security")
        
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        logging.info("일반 ChromeDriver를 사용하여 드라이버를 초기화했습니다.")
    
    driver.set_page_load_timeout(30)
    return driver

# 4. 세션(쿠키) 관리 함수
def save_cookies(driver: webdriver.Chrome):
    """현재 세션의 쿠키를 저장합니다."""
    try:
        with open(COOKIE_FILE, 'wb') as f:
            pickle.dump(driver.get_cookies(), f)
        logging.info(f"로그인 세션 쿠키를 '{COOKIE_FILE}'에 저장했습니다.")
    except Exception as e:
        logging.error(f"쿠키 저장 실패: {e}")

def is_logged_in(driver: webdriver.Chrome) -> bool:
    """로그인 상태 확인 함수 (더 강화된 버전)"""
    try:
        # 더 다양한 로그인 상태 확인 방법
        login_indicators = [
            # 로그아웃 버튼/링크
            (By.PARTIAL_LINK_TEXT, "로그아웃"),
            (By.CSS_SELECTOR, "a[href*='logout']"),
            (By.CSS_SELECTOR, ".header-util__link--logout"),
            (By.XPATH, "//a[contains(text(), '로그아웃')]"),
            (By.XPATH, "//a[contains(@href, 'logout')]"),
            
            # 회원 정보 관련
            (By.CSS_SELECTOR, ".member-info"),
            (By.CSS_SELECTOR, ".user-name"),
            (By.CSS_SELECTOR, ".header-member"),
            (By.CSS_SELECTOR, ".login-user"),
            
            # 마이페이지 관련
            (By.PARTIAL_LINK_TEXT, "마이페이지"),
            (By.CSS_SELECTOR, "a[href*='mypage']"),
            (By.XPATH, "//a[contains(text(), '마이페이지')]"),
            
            # 회원 등급 정보
            (By.CSS_SELECTOR, ".member-grade"),
            (By.CSS_SELECTOR, ".user-grade"),
        ]
        
        for by_type, selector in login_indicators:
            try:
                elements = WebDriverWait(driver, 3).until(
                    EC.presence_of_all_elements_located((by_type, selector))
                )
                for element in elements:
                    if element.is_displayed():
                        logging.debug(f"로그인 상태 확인됨: {selector}")
                        return True
            except TimeoutException:
                continue
            except Exception as e:
                logging.debug(f"로그인 상태 확인 중 오류: {e}")
                continue
        
        return False
        
    except Exception as e:
        logging.error(f"로그인 상태 확인 중 오류: {e}")
        return False

def load_cookies(driver: webdriver.Chrome) -> bool:
    """저장된 쿠키를 로드하여 세션을 복원합니다."""
    if not os.path.exists(COOKIE_FILE):
        logging.info("저장된 쿠키 파일이 없습니다.")
        return False
    
    try:
        # 먼저 대한항공 메인 페이지로 이동
        driver.get(f"{BASE_URL}/kr/ko")
        random_delay(2, 3)
        
        # 쿠키 로드 및 적용
        with open(COOKIE_FILE, 'rb') as f:
            cookies = pickle.load(f)
        
        for cookie in cookies:
            try:
                driver.add_cookie(cookie)
            except Exception as e:
                logging.debug(f"쿠키 추가 실패 (무시됨): {e}")
        
        # 페이지 새로고침하여 쿠키 적용
        driver.refresh()
        random_delay(2, 3)
        
        if is_logged_in(driver):
            logging.info("✅ 쿠키를 통해 세션 복원에 성공했습니다.")
            return True
        else:
            logging.warning("쿠키 세션이 만료되었습니다.")
            return False
            
    except Exception as e:
        logging.error(f"쿠키 로드 중 오류: {e}")
        return False

# 5. 로그인 함수 (개선된 버전)
@retry(
    stop=stop_after_attempt(RETRY_ATTEMPTS),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(WebDriverException),
    reraise=True
)
def do_korean_air_login(driver: webdriver.Chrome, user_id: str, password: str) -> bool:
    """완전한 대한항공 로그인 함수 (모든 수정사항 반영)"""
    logging.info("대한항공 로그인을 시도합니다.")
    
    try:
        # 1. 메인 페이지로 이동
        main_url = f"{BASE_URL}/kr/ko"
        logging.info(f"메인 페이지로 이동: {main_url}")
        driver.get(main_url)
        
        # 페이지 로드 완료까지 충분히 대기
        WebDriverWait(driver, 30).until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )
        random_delay(3, 5)
        
        # 현재 URL 확인 (공지사항 페이지로 리다이렉트되었는지 체크)
        current_url = driver.current_url
        logging.info(f"현재 URL: {current_url}")
        
        if "notice" in current_url or "popup" in current_url:
            logging.warning("공지사항 또는 팝업 페이지로 리다이렉트되었습니다. 메인 페이지로 재이동합니다.")
            driver.get(main_url)
            random_delay(3, 5)

        # 2. 모든 팝업 처리 (쿠키 포함)
        logging.info("페이지 팝업 전체 점검을 시작합니다.")
        check_and_handle_popups(driver)

        # 3. 로그인 버튼 찾기 (실제 HTML 구조 기반)
        logging.info("로그인 버튼을 찾습니다.")
        
        # 실제 사이트 구조에 맞는 정확한 선택자들
        login_selectors = [
            # 제공받은 정확한 선택자 (최우선)
            {"by": By.CSS_SELECTOR, "selector": "li.headers__utils--item.-login[data-toggle='login']", "method": "click"},
            {"by": By.CSS_SELECTOR, "selector": "li[data-toggle='login'] kc-button", "method": "click"},
            {"by": By.CSS_SELECTOR, "selector": "kc-button.login-btn", "method": "click"},
            {"by": By.CSS_SELECTOR, "selector": ".headers__utils--item.-login", "method": "click"},
            
            # JavaScript 클릭 버전 (더 안정적)
            {"by": By.CSS_SELECTOR, "selector": "li.headers__utils--item.-login[data-toggle='login']", "method": "js_click"},
            {"by": By.CSS_SELECTOR, "selector": "li[data-toggle='login'] kc-button", "method": "js_click"},
            {"by": By.CSS_SELECTOR, "selector": "kc-button.login-btn", "method": "js_click"},
            
            # XPath 버전
            {"by": By.XPATH, "selector": "//li[@class='headers__utils--item -login'][@data-toggle='login']", "method": "click"},
            {"by": By.XPATH, "selector": "//li[@data-toggle='login']//kc-button", "method": "click"},
            {"by": By.XPATH, "selector": "//kc-button[contains(@class, 'login-btn')]", "method": "click"},
            {"by": By.XPATH, "selector": "//li[@data-toggle='login']//span[text()='로그인']", "method": "click"},
            
            # JavaScript 클릭 XPath 버전
            {"by": By.XPATH, "selector": "//li[@class='headers__utils--item -login'][@data-toggle='login']", "method": "js_click"},
            {"by": By.XPATH, "selector": "//li[@data-toggle='login']//kc-button", "method": "js_click"},
        ]
        
        login_button_found = False
        for i, selector_info in enumerate(login_selectors):
            try:
                by_type = selector_info["by"]
                selector = selector_info["selector"]
                method = selector_info["method"]
                
                logging.debug(f"로그인 버튼 선택자 시도 {i+1}: {selector}")
                
                # 더 짧은 타임아웃으로 빠르게 시도
                element = WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((by_type, selector))
                )
                
                if element.is_displayed():
                    if method == "js_click":
                        driver.execute_script("arguments[0].click();", element)
                    else:
                        human_like_click(driver, element)
                    
                    logging.info(f"✅ 로그인 버튼 클릭 성공: {selector}")
                    login_button_found = True
                    break
                    
            except (TimeoutException, NoSuchElementException):
                continue
            except Exception as e:
                logging.debug(f"로그인 버튼 클릭 시도 중 오류: {e}")
                continue
        
        if not login_button_found:
            logging.warning("로그인 버튼을 찾지 못했습니다. 직접 로그인 페이지로 이동합니다.")
            # 제공받은 정확한 로그인 페이지 URL 사용
            direct_login_url = "https://www.koreanair.com/login?returnUrl=%2F"
            
            try:
                logging.info(f"직접 로그인 페이지 이동: {direct_login_url}")
                driver.get(direct_login_url)
                random_delay(3, 5)
                
                # 로그인 페이지에서도 팝업 처리
                check_and_handle_popups(driver)
                
                # 로그인 폼이 있는지 확인
                WebDriverWait(driver, 15).until(
                    EC.any_of(
                        EC.presence_of_element_located((By.ID, "userID")),
                        EC.presence_of_element_located((By.CSS_SELECTOR, "input[name='userID']")),
                        EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='text']")),
                        EC.presence_of_element_located((By.CSS_SELECTOR, "input[placeholder*='아이디']")),
                        EC.presence_of_element_located((By.CSS_SELECTOR, "input[placeholder*='회원번호']"))
                    )
                )
                logging.info("✅ 직접 로그인 페이지 로드 성공")
                        
            except TimeoutException:
                logging.error(f"직접 로그인 페이지에서도 로그인 폼을 찾을 수 없습니다: {direct_login_url}")
                raise Exception("모든 로그인 페이지 접근 방법이 실패했습니다.")
            except Exception as e:
                logging.error(f"직접 로그인 페이지 이동 실패: {direct_login_url}, 오류: {e}")
                raise Exception("직접 로그인 페이지 접근이 실패했습니다.")
        
        # 4. 로그인 페이지 로드 대기
        WebDriverWait(driver, 20).until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )
        random_delay(2, 3)
        
        # 5. 아이디 입력 (더 강화된 선택자)
        logging.info("아이디를 입력합니다.")
        id_selectors = [
            {"by": By.ID, "selector": "userID", "method": "send_keys", "value": user_id},
            {"by": By.CSS_SELECTOR, "selector": "input[name='userID']", "method": "send_keys", "value": user_id},
            {"by": By.CSS_SELECTOR, "selector": "input[name='userid']", "method": "send_keys", "value": user_id},
            {"by": By.CSS_SELECTOR, "selector": "input[name*='id' i]", "method": "send_keys", "value": user_id},
            {"by": By.CSS_SELECTOR, "selector": "input[placeholder*='아이디']", "method": "send_keys", "value": user_id},
            {"by": By.CSS_SELECTOR, "selector": "input[placeholder*='회원번호']", "method": "send_keys", "value": user_id},
            {"by": By.XPATH, "selector": "//input[@type='text' or @type='email'][1]", "method": "send_keys", "value": user_id},
            {"by": By.CSS_SELECTOR, "selector": ".login-form input[type='text']", "method": "send_keys", "value": user_id}
        ]
        
        if not safe_find_and_click(driver, id_selectors, timeout=20, description="아이디 입력"):
            raise Exception("아이디 입력 필드를 찾을 수 없습니다.")
        
        random_delay(0.5, 1)
        
        # 6. 비밀번호 입력 (더 강화된 선택자)
        logging.info("비밀번호를 입력합니다.")
        password_selectors = [
            {"by": By.ID, "selector": "userPW", "method": "send_keys", "value": password},
            {"by": By.CSS_SELECTOR, "selector": "input[name='userPW']", "method": "send_keys", "value": password},
            {"by": By.CSS_SELECTOR, "selector": "input[name='password']", "method": "send_keys", "value": password},
            {"by": By.CSS_SELECTOR, "selector": "input[type='password']", "method": "send_keys", "value": password},
            {"by": By.CSS_SELECTOR, "selector": "input[placeholder*='비밀번호']", "method": "send_keys", "value": password},
            {"by": By.CSS_SELECTOR, "selector": ".login-form input[type='password']", "method": "send_keys", "value": password}
        ]
        
        if not safe_find_and_click(driver, password_selectors, timeout=15, description="비밀번호 입력"):
            raise Exception("비밀번호 입력 필드를 찾을 수 없습니다.")
        
        random_delay(1, 2)
        
        # 7. 로그인 버튼 클릭 (더 강화된 선택자)
        logging.info("로그인 버튼을 클릭합니다.")
        login_button_selectors = [
            {"by": By.ID, "selector": "btn-login", "method": "click"},
            {"by": By.CSS_SELECTOR, "selector": "button[type='submit']", "method": "click"},
            {"by": By.XPATH, "selector": "//button[contains(., '로그인')]", "method": "click"},
            {"by": By.CSS_SELECTOR, "selector": ".btn-login", "method": "click"},
            {"by": By.CSS_SELECTOR, "selector": "input[type='submit']", "method": "click"},
            {"by": By.CSS_SELECTOR, "selector": ".login-btn", "method": "click"},
            
            # JavaScript 클릭 버전들
            {"by": By.ID, "selector": "btn-login", "method": "js_click"},
            {"by": By.CSS_SELECTOR, "selector": "button[type='submit']", "method": "js_click"},
            {"by": By.XPATH, "selector": "//button[contains(., '로그인')]", "method": "js_click"}
        ]
        
        if not safe_find_and_click(driver, login_button_selectors, timeout=15, description="로그인 버튼 클릭"):
            raise Exception("로그인 버튼을 찾을 수 없습니다.")
        
        # 8. 로그인 완료 대기 및 확인
        logging.info("로그인 완료를 확인합니다...")
        random_delay(3, 5)
        
        # 더 긴 시간 동안 로그인 상태 확인
        for attempt in range(20):  # 20초 동안 확인
            if is_logged_in(driver):
                logging.info("✅ 로그인에 성공했습니다.")
                save_cookies(driver)
                return True
            time.sleep(1)

        # 로그인 실패 시 디버깅 정보 수집
        current_url = driver.current_url
        page_title = driver.title
        logging.error(f"로그인 실패 - 현재 URL: {current_url}, 페이지 제목: {page_title}")
        
        # 에러 메시지 확인
        error_selectors = [
            (By.CSS_SELECTOR, ".error-msg"),
            (By.CSS_SELECTOR, ".alert-danger"),
            (By.XPATH, "//div[contains(@class, 'error')]"),
            (By.CSS_SELECTOR, ".login-error")
        ]
        
        for by_type, selector in error_selectors:
            try:
                error_element = driver.find_element(by_type, selector)
                if error_element.is_displayed():
                    error_text = error_element.text
                    logging.error(f"로그인 에러 메시지: {error_text}")
            except:
                continue
        
        driver.save_screenshot(f"debug_login_failed_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
        raise Exception("로그인 버튼 클릭 후 로그인 상태를 확인할 수 없습니다.")

    except Exception as e:
        logging.error(f"로그인 과정 중 오류 발생: {e}")
        driver.save_screenshot(f"debug_login_error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
        raise


def check_and_handle_popups(driver: webdriver.Chrome):
    """기존 함수명 유지 - 내용만 개선"""
    logging.info("페이지 팝업 전체 점검을 시작합니다.")
    
    try:
        # 페이지 완전 로드 대기
        WebDriverWait(driver, 20).until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )
        random_delay(3, 5)
        
        # 쿠키 팝업 처리
        handle_cookie_popup_simple(driver)
        
        # 기타 팝업들 처리
        try:
            close_buttons = driver.find_elements(By.XPATH, "//button[contains(text(), '닫기')] | //button[contains(text(), 'Close')] | //button[@class='close']")
            for btn in close_buttons:
                if btn.is_displayed():
                    driver.execute_script("arguments[0].click();", btn)
                    logging.info("기타 팝업 닫기 버튼 클릭")
                    random_delay(1, 2)
        except Exception as e:
            logging.debug(f"기타 팝업 처리 중 오류: {e}")
        
        logging.info("✅ 페이지 팝업 전체 점검 완료")
        return True
        
    except Exception as e:
        logging.error(f"페이지 팝업 점검 중 오류: {e}")
        return False


def handle_cookie_popup_simple(driver: webdriver.Chrome):
    """기존 함수명 유지 - 대기 시간 늘리고 정확한 선택자 사용"""
    logging.info("쿠키 팝업 처리를 시작합니다.")
    
    try:
        # 1. 더 긴 대기 시간
        random_delay(5, 8)
        
        # 2. 쿠키 팝업이 나타날 때까지 최대 15초 대기
        popup_found = False
        for attempt in range(15):
            try:
                # 정확한 대한항공 쿠키 팝업 선택자 확인
                popup_element = driver.find_element(By.CSS_SELECTOR, ".biscuit-banner__content")
                if popup_element.is_displayed():
                    logging.info("✅ 쿠키 팝업 발견!")
                    popup_found = True
                    break
            except:
                pass
            
            # 대안 선택자들
            alternative_selectors = [
                "#biscuitBanner",
                ".biscuit-banner__aligner", 
                "div[aria-labelledby='biscuitBannerTitle']"
            ]
            
            for selector in alternative_selectors:
                try:
                    element = driver.find_element(By.CSS_SELECTOR, selector)
                    if element.is_displayed():
                        logging.info(f"✅ 쿠키 팝업 발견 (대안): {selector}")
                        popup_found = True
                        break
                except:
                    continue
            
            if popup_found:
                break
                
            time.sleep(1)
        
        if not popup_found:
            logging.info("쿠키 팝업이 없습니다. 건너뜁니다.")
            return True
        
        # 3. 동의 버튼 클릭 (정확한 선택자 우선)
        button_selectors = [
            "button.button.-rounded.-confirm",  # 가장 정확한 선택자
            ".biscuit-banner__button-box button:first-child",
            "//button[contains(text(), '동의합니다')]",
            "//button[contains(text(), '동의')]"
        ]
        
        button_clicked = False
        for selector in button_selectors:
            try:
                if selector.startswith("//"):
                    button = driver.find_element(By.XPATH, selector)
                else:
                    button = driver.find_element(By.CSS_SELECTOR, selector)
                
                if button.is_displayed() and button.is_enabled():
                    # 스크롤해서 보이게 만들기
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", button)
                    random_delay(1, 2)
                    
                    # JavaScript 클릭
                    driver.execute_script("arguments[0].click();", button)
                    logging.info(f"✅ 동의 버튼 클릭 성공: {selector}")
                    button_clicked = True
                    break
            except Exception as e:
                logging.debug(f"버튼 선택자 {selector} 실패: {e}")
                continue
        
        if button_clicked:
            random_delay(2, 3)
            
            # 팝업이 사라졌는지 확인
            try:
                popup_element = driver.find_element(By.CSS_SELECTOR, ".biscuit-banner__content")
                if not popup_element.is_displayed():
                    logging.info("✅ 쿠키 팝업이 성공적으로 사라졌습니다.")
                    return True
            except:
                logging.info("✅ 쿠키 팝업 요소가 제거되었습니다.")
                return True
        
        # 4. 실패한 경우 전체 버튼 스캔
        try:
            all_buttons = driver.find_elements(By.TAG_NAME, "button")
            logging.info(f"전체 {len(all_buttons)}개 버튼을 스캔합니다.")
            
            for button in all_buttons:
                try:
                    if button.is_displayed() and button.is_enabled():
                        button_text = button.text.strip().lower()
                        if any(keyword in button_text for keyword in ['동의', 'accept', '확인']):
                            logging.info(f"스캔으로 동의 버튼 발견: '{button.text}'")
                            driver.execute_script("arguments[0].click();", button)
                            logging.info("✅ 스캔으로 동의 버튼 클릭 성공")
                            random_delay(2, 3)
                            return True
                except:
                    continue
        except Exception as e:
            logging.warning(f"전체 버튼 스캔 실패: {e}")
        
        logging.warning("⚠️ 쿠키 팝업 처리에 실패했지만 계속 진행합니다.")
        return False
        
    except Exception as e:
        logging.error(f"쿠키 팝업 처리 중 오류: {e}")
        return False

# 6. 좌석 확인 함수 (개선된 버전)
@retry(
    stop=stop_after_attempt(RETRY_ATTEMPTS),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(WebDriverException),
    reraise=True
)
def check_seat_availability(driver: webdriver.Chrome, search_info: dict) -> bool:
    """설정된 정보에 따라 마일리지 좌석을 검색하고 결과를 반환합니다."""
    desc = search_info['description']
    origin = search_info['origin']
    dest = search_info['destination']
    dep_date = search_info['departure_date']
    cabin = search_info['cabin_class']
    
    logging.info(f"--- '{desc}' 검색 시작 ---")
    
    try:
        # 예약 페이지로 이동
        booking_urls = [
            f"{BASE_URL}/kr/ko/booking/ticket",
            f"{BASE_URL}/kr/ko/booking",
            f"{BASE_URL}/kr/ko"
        ]
        
        for url in booking_urls:
            try:
                driver.get(url)
                random_delay(3, 5)
                
                # 페이지 로드 완료 대기
                WebDriverWait(driver, 20).until(
                    lambda d: d.execute_script("return document.readyState") == "complete"
                )
                break
            except Exception as e:
                logging.warning(f"URL {url} 접속 실패: {e}")
                continue
        
        wait = WebDriverWait(driver, 20)
        
        # '마일로 예매' 탭 선택 (여러 선택자 시도)
        mile_tab_selectors = [
            {"by": By.ID, "selector": "tab-2-2", "method": "js_click"},
            {"by": By.CSS_SELECTOR, "selector": "button[data-tab='mile']", "method": "js_click"},
            {"by": By.XPATH, "selector": "//button[contains(text(), '마일로 예매')]", "method": "js_click"},
            {"by": By.CSS_SELECTOR, "selector": ".tab-mile", "method": "js_click"}
        ]
        
        if not safe_find_and_click(driver, mile_tab_selectors, timeout=15, description="마일로 예매 탭"):
            logging.warning("마일로 예매 탭을 찾지 못했습니다. 기본 상태에서 진행합니다.")
        
        random_delay(1, 2)
        
        # 항공편 정보 입력
        # 출발지
        origin_selectors = [
            {"by": By.ID, "selector": "search-flight-from"},
            {"by": By.CSS_SELECTOR, "selector": "input[name='from']"},
            {"by": By.CSS_SELECTOR, "selector": "input[placeholder*='출발지']"}
        ]
        
        # JavaScript로 직접 값 설정 시도
        js_commands = [
            f"document.getElementById('search-flight-from').value = '{origin}';",
            f"document.getElementById('search-flight-to').value = '{dest}';",
            f"document.getElementsByName('search-flight-date-from')[0].value = '{dep_date.replace('.', '-')}';"
        ]
        
        for cmd in js_commands:
            try:
                driver.execute_script(cmd)
                logging.debug(f"JavaScript 명령 실행: {cmd}")
            except Exception as e:
                logging.debug(f"JavaScript 명령 실행 실패: {cmd}, 오류: {e}")
        
        logging.info("출발/도착/날짜 정보를 입력했습니다.")
        random_delay(1, 2)

        # 검색 버튼 클릭 (여러 선택자 시도)
        search_selectors = [
            {"by": By.CSS_SELECTOR, "selector": ".search-flight__button", "method": "js_click"},
            {"by": By.CSS_SELECTOR, "selector": "button[type='submit']", "method": "js_click"},
            {"by": By.XPATH, "selector": "//button[contains(text(), '검색')]", "method": "js_click"},
            {"by": By.CSS_SELECTOR, "selector": ".btn-search", "method": "js_click"}
        ]
        
        if not safe_find_and_click(driver, search_selectors, timeout=15, description="검색 버튼"):
            raise Exception("검색 버튼을 찾을 수 없습니다.")

        # 결과 페이지 로딩 대기 (더 긴 시간)
        logging.info("검색 결과를 기다리는 중...")
        
        # 여러 가지 로딩 완료 지표 확인
        loading_indicators = [
            (By.CLASS_NAME, "flight-list--award"),
            (By.CSS_SELECTOR, ".flight-list"),
            (By.CSS_SELECTOR, ".search-result"),
            (By.XPATH, "//div[contains(@class, 'flight')]")
        ]
        
        result_loaded = False
        for by_type, selector in loading_indicators:
            try:
                wait.until(EC.presence_of_element_located((by_type, selector)))
                result_loaded = True
                logging.info("결과 페이지 로드를 완료했습니다.")
                break
            except TimeoutException:
                continue
        
        if not result_loaded:
            logging.warning("결과 페이지 로드를 확인하지 못했습니다. 계속 진행합니다.")
        
        random_delay(3, 5)

        # 좌석 가용성 확인
        cabin_map = {
            'economy': [
                "//div[contains(@class, 'flight-select-list__item--economy')]//button[contains(@class, 'flight-select-list__button')]",
                "//div[contains(@class, 'economy')]//button[not(@disabled)]",
                "//button[contains(@class, 'economy') and not(@disabled)]"
            ],
            'prestige': [
                "//div[contains(@class, 'flight-select-list__item--prestige')]//button[contains(@class, 'flight-select-list__button')]",
                "//div[contains(@class, 'prestige')]//button[not(@disabled)]",
                "//button[contains(@class, 'prestige') and not(@disabled)]"
            ],
            'first': [
                "//div[contains(@class, 'flight-select-list__item--first')]//button[contains(@class, 'flight-select-list__button')]",
                "//div[contains(@class, 'first')]//button[not(@disabled)]",
                "//button[contains(@class, 'first') and not(@disabled)]"
            ]
        }
        
        xpaths = cabin_map.get(cabin.lower(), cabin_map['economy'])
        
        for xpath in xpaths:
            try:
                available_seats = driver.find_elements(By.XPATH, xpath)
                if available_seats:
                    logging.info(f"✅ 좌석 발견! [{desc}] - {len(available_seats)}개의 옵션")
                    return True
            except Exception as e:
                logging.debug(f"좌석 확인 중 오류 (계속 진행): {e}")
                continue
        
        logging.info(f"❌ 좌석 없음. [{desc}]")
        return False

    except Exception as e:
        logging.error(f"'{desc}' 검색 중 오류 발생: {e}")
        driver.save_screenshot(f"debug_search_error_{desc}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
        raise

# 7. 메인 실행 로직
def main():
    setup_logging()
    logging.info("="*55)
    logging.info("  대한항공 마일리지 좌석 확인 스크립트 시작")
    logging.info("="*55)
    
    try:
        # 설정 파일 로드
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        global_settings = config.get('global_settings', {})
        searches = config.get('searches', [])
        
        if not searches:
            logging.error("설정 파일에 검색할 항공편이 없습니다.")
            return
            
    except Exception as e:
        logging.critical(f"설정 파일({CONFIG_FILE}) 로드 실패: {e}")
        return

    # 환경 변수에서 로그인 정보 가져오기
    USER_ID = os.getenv("KOREAN_AIR_ID")
    USER_PASSWORD = os.getenv("KOREAN_AIR_PASSWORD")
    
    if not USER_ID or not USER_PASSWORD:
        logging.critical("환경 변수에서 로그인 정보를 찾을 수 없습니다.")
        logging.critical("KOREAN_AIR_ID와 KOREAN_AIR_PASSWORD를 .env 파일에 설정해주세요.")
        return

    driver = None
    try:
        # 웹 드라이버 초기화
        use_uc = global_settings.get('use_undetected_chromedriver', True)
        driver = init_driver(use_uc=use_uc)
        
        # 로그인 세션 확인 및 설정
        login_success = False
        
        # 1. 먼저 저장된 쿠키로 세션 복원 시도
        if load_cookies(driver):
            login_success = True
            logging.info("저장된 세션을 성공적으로 복원했습니다.")
        else:
            # 2. 쿠키 복원 실패 시 새로 로그인
            logging.info("저장된 세션이 없거나 만료되어 새로 로그인합니다.")
            try:
                if do_korean_air_login(driver, USER_ID, USER_PASSWORD):
                    login_success = True
                    logging.info("새 로그인에 성공했습니다.")
                else:
                    logging.error("새 로그인에 실패했습니다.")
            except Exception as e:
                logging.error(f"로그인 과정에서 오류 발생: {e}")
        
        if not login_success:
            logging.critical("로그인에 최종 실패하여 스크립트를 종료합니다.")
            return
        
        # 메인 실행 루프
        loop_count = 0
        while True:
            loop_count += 1
            logging.info(f"\n--- 검색 루프 #{loop_count} 시작 ---")
            
            # 루프 시작 전 세션 만료 확인 (5번째 루프마다)
            if loop_count % 5 == 0:
                if not is_logged_in(driver):
                    logging.warning("세션이 만료되어 재로그인을 시도합니다.")
                    try:
                        if not do_korean_air_login(driver, USER_ID, USER_PASSWORD):
                            logging.critical("재로그인에 실패하여 루프를 중단합니다.")
                            break
                    except Exception as e:
                        logging.error(f"재로그인 중 오류: {e}")
                        break
            
            # 각 검색 항목 처리
            active_searches = [s for s in searches if s.get('enabled', True)]
            if not active_searches:
                logging.info("활성화된 검색 항목이 없습니다.")
                break
            
            for i, search_item in enumerate(active_searches):
                logging.info(f"--- {i+1}/{len(active_searches)}번째 항목 확인 ---")
                
                try:
                    # 좌석 가용성 확인
                    if check_seat_availability(driver, search_item):
                        # 좌석 발견 시 알림 발송
                        title = "✈️ 대한항공 마일리지 좌석 발견! ✈️"
                        message = (
                            f"<b>{search_item['description']}</b>\n\n"
                            f"<b>노선:</b> {search_item['origin']} ➡️ {search_item['destination']}\n"
                            f"<b>날짜:</b> {search_item['departure_date']}\n"
                            f"<b>좌석:</b> {search_item['cabin_class'].capitalize()}\n\n"
                            f"<b>확인 시간:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
                            "🚨 지금 바로 예약하세요! 마일리지 좌석은 빠르게 마감됩니다."
                        )
                        
                        # 텔레그램 알림 발송
                        send_telegram_alert(title, message)
                        
                        # 중복 알림 방지를 위해 해당 항목 비활성화
                        search_item['enabled'] = False
                        search_item['last_notified'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                        
                        logging.info(f"🎉 좌석 발견 알림 발송 완료: {search_item['description']}")
                    
                except Exception as e:
                    logging.error(f"'{search_item['description']}' 확인 중 오류 발생: {e}")
                    
                    # 연속된 오류 발생 시 잠시 대기
                    if "timeout" in str(e).lower() or "element" in str(e).lower():
                        logging.info("요소 관련 오류로 인해 잠시 대기합니다.")
                        random_delay(10, 15)

                # 검색 항목 간 대기
                if i < len(active_searches) - 1:
                    delay_range = global_settings.get('delay_between_searches_seconds', [15, 30])
                    delay_time = random.uniform(delay_range[0], delay_range[1])
                    logging.info(f"다음 검색까지 {delay_time:.1f}초 대기...")
                    time.sleep(delay_time)
            
            # 설정 파일 업데이트 (변경사항 저장)
            try:
                with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                    yaml.dump(config, f, allow_unicode=True, sort_keys=False, indent=2)
                logging.debug("설정 파일 업데이트 완료.")
            except Exception as e:
                logging.error(f"설정 파일 저장 실패: {e}")

            # 모든 검색이 비활성화되었는지 확인
            remaining_active = [s for s in searches if s.get('enabled', True)]
            if not remaining_active:
                logging.info("🎯 모든 검색 항목에서 좌석을 발견했거나 비활성화되었습니다.")
                logging.info("스크립트를 종료합니다.")
                break

            # 다음 루프까지 대기
            interval = global_settings.get('run_interval_minutes', 60)
            logging.info(f"--- 검색 루프 #{loop_count} 완료 ---")
            logging.info(f"다음 전체 검색까지 {interval}분 대기... (Ctrl+C로 중단 가능)")
            
            try:
                time.sleep(interval * 60)
            except KeyboardInterrupt:
                logging.info("사용자가 대기 중 스크립트를 중단했습니다.")
                break

    except KeyboardInterrupt:
        logging.info("사용자에 의해 스크립트가 중단되었습니다.")
    except Exception as e:
        logging.critical(f"메인 로직 실행 중 심각한 오류 발생: {e}", exc_info=True)
        if driver:
            driver.save_screenshot(f"debug_critical_error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
    finally:
        if driver:
            try:
                driver.quit()
                logging.info("웹 드라이버를 정상적으로 종료했습니다.")
            except Exception as e:
                logging.error(f"웹 드라이버 종료 중 오류: {e}")
        
        logging.info("="*55)
        logging.info("  대한항공 마일리지 좌석 확인 스크립트 종료")
        logging.info("="*55)

# 8. 설정 파일 생성 함수
def create_sample_config():
    """샘플 설정 파일을 생성합니다."""
    sample_config = {
        'global_settings': {
            'delay_between_searches_seconds': [15, 30],
            'run_interval_minutes': 60,
            'use_undetected_chromedriver': True
        },
        'searches': [
            {
                'enabled': True,
                'description': "뉴욕-인천 일반석 (2025.10.13)",
                'origin': "JFK",
                'destination': "ICN",
                'departure_date': "2025-10-13",
                'cabin_class': "economy",
                'last_notified': None
            },
            {
                'enabled': True,
                'description': "인천-뉴욕 일반석 (2025.10.01)",
                'origin': "ICN",
                'destination': "JFK",
                'departure_date': "2025-10-01",
                'cabin_class': "economy",
                'last_notified': None
            }
        ]
    }
    
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            yaml.dump(sample_config, f, allow_unicode=True, sort_keys=False, indent=2)
        logging.info(f"샘플 설정 파일 '{CONFIG_FILE}'을 생성했습니다.")
        print(f"\n✅ 샘플 설정 파일이 '{CONFIG_FILE}'에 생성되었습니다.")
        print("파일을 열어서 원하는 항공편 정보로 수정한 후 다시 실행해주세요.\n")
    except Exception as e:
        logging.error(f"샘플 설정 파일 생성 실패: {e}")

if __name__ == "__main__":
    import sys
    
    # 설정 파일이 없으면 샘플 생성
    if not os.path.exists(CONFIG_FILE):
        setup_logging()
        logging.info(f"설정 파일 '{CONFIG_FILE}'이 없습니다. 샘플 파일을 생성합니다.")
        create_sample_config()
        sys.exit(0)
    
    # 메인 실행
    main()