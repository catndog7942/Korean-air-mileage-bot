import requests
import json
import time
import yaml
import logging
import os
import random
from datetime import datetime
from dotenv import load_dotenv

# 텔레그램 알림 함수 임포트 (기존과 동일)
try:
    from bot import send_telegram_alert
except ImportError:
    def send_telegram_alert(title, message):
        logging.warning("bot.py를 찾을 수 없어 텔레그램 알림을 전송할 수 없습니다.")
        print(f"\n--- 알림 내용 ---\n제목: {title}\n내용: {message}\n-----------------")

# 기존 설정들과 동일
load_dotenv()

# SSL 경고 비활성화
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

LOG_FILE_NAME = "korean_air_checker.log"
CONFIG_FILE = "korean_air_config.yaml"
DEFAULT_TIMEOUT = 10
RETRY_ATTEMPTS = 2

def setup_logging():
    """스크립트의 로깅 시스템을 설정합니다. (기존과 동일)"""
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

def get_session_cookies_from_browser():
    """브라우저에서 수동으로 복사한 쿠키를 반환합니다."""
    cookies = {
        "T": "%7B%22access_token%22%3A%22eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiIxMjE1MTkxNTk5NzIiLCJqdGkiOiJmYTFkYTU3NC00ZTQ0LTQ5MzYtYTQxNi01MDk2MTZjZDc1NWUiLCJpYXQiOjE3NDk3NzA3NjIsImV4cCI6MTc0OTc3MzE2Miwic2NvcGUiOiJhY2Nlc3MiLCJhdXRob3JpdGllcyI6W10sInBheWxvYWQiOnt9fQ.i7UhV-7JT0LUlalXfARsTsoN_AvlQca9JdMxC8Vj14qx0WeHTCJ0njkMp5fZ21wZ24d1UkLj9xq0a08wsFm-v9UNbYOGFdWxu6cVXC2jH_Vn2pENbFL0kHe8PSOLg4Yq63g3qz-m4IfBX2jR4CEjXnOEVuy7zbfQfl4o4fqB-bblQn-pIk8bQ7Vqh093TzB45swYqH0Sbfod1NpUeDQiQRsFGmukhFJQEZImRcRZoK3axLA2oo9C_UnfYbvs-TK-YJOrailzLLyURjnLTpMMJWSq4jwqjB7wObWOJYiOLrH6wUDaGeeKZIk47oPGiK6-7bHf4gQod-1jLIaTF22ZLg%22%2C%22refresh_token%22%3A%22%22%2C%22expires_in%22%3A2400000%7D",
        "_abck": "1DDB0156D728931508AAB7636DBD0C5F~0~YAAQDNojFzrHJlGXAQAAXS92Zg6yKtk30jfo8mTVCS4h5qpmTWK/TJ4feUdfyTn4VvVZ+EcZicKXApHBOSXCG63mFjFqkHGzYhY4G9Zn9tTFWZBUxIt56oLV2OhtuzcywrUkXmxvwR7BnazjhWfPj+g0juLiDsxWG44N9tWhMG9AboymBXWzYfNJZS7eDm1rtIMbyo/SAvhjk0ii9vpyQ8lS/UvcMEEHbtitueXoxDBg8Idbe1CQw2+eNOCo1fBeA75vGmsY+JjfpxilIW5QdcGNaJGHp8cagMgX8eD6QUug035LPN1LPw9i9yS2r+DUS9N71yTUdBAgzX0bevB+BnkCwPhc/8AX4e4dcibaB8/RRNwtdWVm6IFCYzUobIyVcMOv5m2t9YBXN8h+lP1aAehiSxZFqEZ+Ju/JzTjQI335NAmMGxPeDGVCxyic/qQZuaooMxsGIEukKj/0EMIZrbcMP9NxGAKxhFYh3yWfPG3DCd0VgFJYL61jsT/FqZ1Xqz7y9lFOKxJZCwMnmu35s0oqWl/goB9DmnvgBqNluukFZ0vpJ2nXnAr1GWBK/aIpZoRTXhD+qU9lJbKrLqqKlJAHvuxfprmfLy+51WRXUsXX8DDojZ2gSB1wUvnb3TqdDPF5MiYBxtcXVKQ42EKUafUCnPoSRnxZwzJhcsWzxEfXkxteA/CWGhlN/YoCyZxt1KWKPJ+K6nuhwONgs+rc5lydjhLaBcnz4Yh59XbXeyrXt2cANVtNgVkOEYaKKlBJ9xiDAt9eqNrdnjktSnbXsEU8EwB5P3nAU+mjd59JrDcTEBsOlgI9JiLimDJfIyPE6Ru/0a3HObeMPyLUpkkil2vemmz7OD1RPdAf6Mg+a6rJXEpIiyeY44IJIzco~-1~-1~-1",
        "_fbp": "fb.1.1749603267653.732388816715902690",
        "_ga": "GA1.1.919337427.1749603270",
        "_ga_YSSH8WPXW5": "GS2.1.s1749770577$o8$g1$t1749770712$j54$l0$h0",
        "_gcl_au": "1.1.448641756.1749603270",
        "aa_login_type": "normal",
        "ak_bmsc": "CE90C19C5D29ADADEB47C927E370737A~000000000000000000000000000000~YAAQDdojF6p5XGKXAQAASB90ZhwDtnqQykEHQsv1qAO6jZLqEs9KjZbzTJ3aAc8LLITXD06mGM70SercDIEM74Gl/WfqFirG2LgFKfc3Qb1K9mYnQfCY9fed6AT17AFdq8Xf3FPQU4t7UwzaIjA2B6opBBPRPg3CLZ3Ko61NJFO8WuWKliI6XL2xTt7r36y+Ecm8FlXCIUg87IrZsh7SJh0f7ZyB7raRQWcO3RD6ENoScfsjn/PP/CyVCQiGO0I8gsDKGa6YNrYIS2fyRSghtIA6C5qv4KDS8cBtPCVvVNbMkyu+wZG9pbVYzhDyW/ZQ9/ypUKYEtmdW6mjZgNeVZOxkBoL1iOvwkYqkZzBxrv7PwP9ur86j8rWm7EBbePi6jPbjOlJDtqTN4wHG71eudEBiSPNlVNzZ284RlduZtw==",
        "AKA_A2": "A",
        "bm_lso": "436CDEEB121F67388CC8DB2495EEE0D81BC48006126FC62BADF05A2F2BBCC733~YAAQDdojF3m2XGKXAQAA/i52ZgP2EkSt2CAw6fTSYc3nlbR+7WaWYL8pZ24oYcsJ2SvzXIeJ2igHCHX6LG5kO4vOBCjfUWnqMaNI5GWNj0MUY6PS4hl9w7DTxBYuKj7Sxw+BwI2gd4UIUdW1EqbCgcIhycsbsKGS6bboVOe5RzfyLfFyd0QQQHf2guM1DZgBgTaescSLQtS3HDMpjDAHRO01n7XFJ5b07Lo/9+bf2qWZ1KLfCpWtnB9JvgaIYFOQ3wU0vYCHgCuzVhjMe03uoz/J7HcPuvJaVGnMNW2jC5UtVRclYHTB2/kH/9K1hO3aAX3Sj6UNslbQk/mrihmhF2BIzB137Myy8VvUzZ9dGRKevIO3VpxeZ0DD2eFXT8TrgV6QxNydUaI9nKVYws0xhAMyo7xjvkxdfmbcHnTwCvvPqlzIiI619/6FFPOa2K/tUqElj/HBui4d40zdhsfijA==",
        "bm_s": "YAAQDNojFxbNJlGXAQAAwV12ZgM6AUMMu9dVz6QbZuMvf+dW/SVBY2MfrSTB94MBMq4sxdxWsRFXpoUQOLiLMXqVs1PDxhYu5WObJpD80fqsQMTZfYqd+rFO+IGexPrI4egQAYBJRQMgYWgzwcP7klslfnIUWk65FrVp9jp4KDsESR47xXFfKR+0ixS7tlaMRCjGWOfvNFMybhFfr4ndxY+odtekWmQtm3e4pheARxKZCFTNi7VhwfbVl+Usv9lzur0JTjIAdbF0Fn7OKeuPv30V+DBo66yW78LNNDdN+JQ8agJuQxvcplz1ZBsYyR0ATrVr3UkmycnHvl/tEgwdOOe2LW1wJkRhkhEjhSbHRdMmaZs6SiVKJ12uR2sBLND6bVO1wR7s2y/ZbMdu4jgAZlAJO5KAfj9XRdai+a9ffnMiuSGevHywJE+E1O639tOkPHHw9TVYfmUWzXFIzSWPgPUOdinRwTfpVrLegCQ37OPoig6hSNOPTgNhFq4PgKbMcYC4Ph/vgOQMeqzAzu9BG7kfH+7nZI1D9JpuS8dEjpj73d2UZCxn7l1J0Z9NHeI23IRhd9SdVw==",
        "bm_so": "436CDEEB121F67388CC8DB2495EEE0D81BC48006126FC62BADF05A2F2BBCC733~YAAQDdojF3m2XGKXAQAA/i52ZgP2EkSt2CAw6fTSYc3nlbR+7WaWYL8pZ24oYcsJ2SvzXIeJ2igHCHX6LG5kO4vOBCjfUWnqMaNI5GWNj0MUY6PS4hl9w7DTxBYuKj7Sxw+BwI2gd4UIUdW1EqbCgcIhycsbsKGS6bboVOe5RzfyLfFyd0QQQHf2guM1DZgBgTaescSLQtS3HDMpjDAHRO01n7XFJ5b07Lo/9+bf2qWZ1KLfCpWtnB9JvgaIYFOQ3wU0vYCHgCuzVhjMe03uoz/J7HcPuvJaVGnMNW2jC5UtVRclYHTB2/kH/9K1hO3aAX3Sj6UNslbQk/mrihmhF2BIzB137Myy8VvUzZ9dGRKevIO3VpxeZ0DD2eFXT8TrgV6QxNydUaI9nKVYws0xhAMyo7xjvkxdfmbcHnTwCvvPqlzIiI619/6FFPOa2K/tUqElj/HBui4d40zdhsfijA==",
        "bm_ss": "ab8e18ef4e",
        "bm_sv": "C622B4D8A1A24DB2AAAAA2F4BBEB7C66~YAAQDNojFxfNJlGXAQAAwV12ZhwNzc7cPHur1GhdB3TZSqoPpB8UkBfbg9+5QQMu3ecq1/QlV26Ah5IJlzQ8VnPmpAcKx24YgTUplD/vHgLQL+bgiISyP+r2OtuK+hA4ftsxrqxGocE0QP7LkFB6ha2eBISf5H6MZj0aqH1vCDvBEwr/pNtT2uT/S/bcaJN1ZLj5/TxxRBDvYfARKm3YSI2JACsNCcvoQVPa/hnd3g+lS7oGN4nBhEsMXCV0ubTcxLrCxw==~1",
        "bm_sz": "975355AB473F7E427FBD4282F465BC1B~YAAQDdojF3u2XGKXAQAA/i52ZhzgI/zF+gc3B3I8GAmDss1yib4JdihNvfmhepg56r7vS2dpbfwncEu636Y1HBtof8C1nzcc8QttiwjUEB/BRpIM/H7L1ZSMmREB471K/GHNu77nD2lOhzvpSpSXjw20KnXeacjH0KoKwn37+6PLVc26ElM8YLJbW7yKNpY59Fn8VBZeyjH3l94Zrfw91ELWWyopa7wlCNRID7lBgrhoU/Y1FSavaVZ4uA7VKRh6/CZchO4CYkBx2fD72rYT0l1llBEoNJDx68oWT5SPtqikaTahGcmDBVJtMh0UD8muNoUKEorcOxoDwpZ05qI38/DWtPHP0hdSrl2J63GGKdca/aD36qqXjyyuuZjQGkpz3Q3f+O8tqhhNNdfKlRsrDQ==",
        "dtCookie": "v_4_srv_5_sn_0GGJNI1CP573MO2F4V13C8BHH9O4654V_app-3A4ba248ddb8853bde_0_ol_0_perc_100000_mul_1",
        "dtPC": "-27755$170574495_729h-vKTRLCKFCKUJNERWQFRCCSHIQKLNPQFRM-0e0",
        "dtSa": "-",
        "hcountry": "kr",
        "hlang": "ko",
        "KECONSENT": "NC:1|QM:1|DT:1|GM:1|GA:1|EM:1|IS:1|AC:1|KP:1|SP:1|PC:1|MC:1|GD:1|MP:1|FL:1|KA:1|NA:1|TS:1749603555178",
        "loginuuid": "20250613817643986038346200000W",
        "popupCustomAlarmTooltip": "N"
    }
    
    logging.info("브라우저 쿠키 로드 완료 (2025-06-13 T토큰 포함)")
    return cookies

def check_seat_availability(session_cookies: dict, search_info: dict) -> bool:
    """API를 직접 호출하여 마일리지 좌석을 검색하고 결과를 반환합니다."""
    desc = search_info['description']
    origin = search_info['origin']
    dest = search_info['destination']
    dep_date_str = search_info['departure_date']
    trip_type = search_info.get('trip_type', 'OW')
    
    logging.info(f"--- '{desc}' API 검색 시작 ---")
    logging.info(f"여행 타입: {'왕복' if trip_type == 'RT' else '편도'}")
    
    try:
        # API 엔드포인트
        url = "https://www.koreanair.com/api/ap/booking/avail/awardAvailability"
        
        # 요청 헤더 (더 완전한 브라우저 시뮬레이션)
        headers = {
            "accept": "application/json",
            "accept-encoding": "gzip, deflate, br, zstd",
            "accept-language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
            "cache-control": "no-cache",
            "channel": "pc",
            "content-type": "application/json",
            "origin": "https://www.koreanair.com",
            "pragma": "no-cache",
            "referer": "https://www.koreanair.com/booking/select-award-flight/departure",
            "sec-ch-ua": '"Google Chrome";v="137", "Chromium";v="137", "Not/A)Brand";v="24"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
            "x-requested-with": "XMLHttpRequest",
            "x-queueit-ajaxpageurl": "https%3A%2F%2Fwww.koreanair.com%2Fbooking%2Fselect-award-flight%2Fdeparture"
        }
        
        # 세션 ID 헤더 추가 (쿠키에서 추출)
        if 'ksessionid' in session_cookies:
            headers['ksessionid'] = session_cookies['ksessionid']
        if 'loginuuid' in session_cookies:
            headers['loginuuid'] = session_cookies['loginuuid']
        
        # 요청 데이터 구성
        payload = {
            "commercialFareFamilies": ["KEBONUSALL"],
            "currency": "",
            "sta": False,
            "segmentList": [
                {
                    "departureDate": dep_date_str.replace('-', ''),
                    "departureAirport": origin,
                    "arrivalAirport": dest
                }
            ],
            "travelers": [
                {
                    "travellerType": "ADT",
                    "fqtvNumber": search_info.get('frequent_flyer_number', ''),
                    "lastName": search_info.get('last_name', ''),
                    "firstName": search_info.get('first_name', ''),
                    "discountCode": ""
                }
            ],
            "corporateCode": "string"
        }
        
        # 왕복인 경우 복귀 세그먼트 추가
        if trip_type == 'RT' and search_info.get('return_date'):
            payload["segmentList"].append({
                "departureDate": search_info['return_date'].replace('-', ''),
                "departureAirport": dest,
                "arrivalAirport": origin
            })
        
        logging.info(f"API 요청 시작: {url}")
        logging.debug(f"요청 데이터: {json.dumps(payload, indent=2, ensure_ascii=False)}")
        
        # API 요청 (SSL 검증 비활성화)
        response = requests.post(
            url,
            headers=headers,
            cookies=session_cookies,
            json=payload,
            timeout=DEFAULT_TIMEOUT,
            verify=False  # SSL 인증서 검증 비활성화
        )
        
        logging.info(f"응답 상태 코드: {response.status_code}")
        
        if response.status_code == 200:
            try:
                result = response.json()
                logging.info("API 응답 성공!")
                logging.debug(f"응답 내용: {json.dumps(result, indent=2, ensure_ascii=False)}")
                
                # 좌석 가용성 확인 (응답 구조에 따라 수정 필요)
                if result and isinstance(result, dict):
                    if 'data' in result or 'segments' in result or 'flights' in result:
                        logging.info(f"✅ 좌석 발견 가능성! [{desc}]")
                        return True
                    else:
                        logging.info(f"❌ 좌석 없음. [{desc}]")
                        return False
                else:
                    logging.warning(f"예상하지 못한 응답 형식: {result}")
                    return False
                    
            except json.JSONDecodeError as e:
                logging.error(f"JSON 파싱 오류: {e}")
                logging.error(f"원본 응답: {response.text[:500]}...")
                return False
        else:
            logging.error(f"API 요청 실패: {response.status_code}")
            logging.error(f"응답 내용: {response.text[:500]}...")
            
            if response.status_code == 401:
                logging.error("인증 실패 - 로그인 세션이 만료되었을 수 있습니다.")
            elif response.status_code == 403:
                logging.error("접근 거부 - 봇 탐지에 걸렸을 수 있습니다.")
            
            return False
            
    except requests.exceptions.Timeout:
        logging.error(f"'{desc}' API 요청 시간 초과")
        return False
    except requests.exceptions.RequestException as e:
        logging.error(f"'{desc}' API 요청 중 네트워크 오류: {e}")
        return False
    except Exception as e:
        logging.error(f"'{desc}' 검색 중 예상치 못한 오류: {e}", exc_info=True)
        return False

def main():
    """메인 실행 함수"""
    setup_logging()
    logging.info("="*55)
    logging.info("  대한항공 API 직접 호출 스크립트 시작")
    logging.info("="*55)
    
    try:
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        global_settings = config.get('global_settings', {})
        searches = config.get('searches', [])
    except Exception as e:
        logging.critical(f"설정 파일({CONFIG_FILE}) 로드 실패: {e}")
        return

    # 세션 쿠키 획득
    session_cookies = get_session_cookies_from_browser()
    if not session_cookies:
        logging.critical("세션 쿠키를 가져올 수 없어 스크립트를 종료합니다.")
        return

    try:
        while True:
            active_searches = [s for s in searches if s.get('enabled', True)]
            if not active_searches:
                logging.info("모든 검색 항목이 비활성화되어 종료합니다.")
                break
            
            for search_item in active_searches:
                try:
                    # 필수 필드 확인
                    required_fields = ['frequent_flyer_number', 'last_name', 'first_name']
                    missing_fields = [field for field in required_fields if not search_item.get(field)]
                    
                    if missing_fields:
                        logging.warning(f"'{search_item['description']}' 검색 건너뜀 - 누락된 필드: {missing_fields}")
                        continue
                    
                    if check_seat_availability(session_cookies, search_item):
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
        logging.info("="*55)
        logging.info("  스크립트 종료")
        logging.info("="*55)

if __name__ == "__main__":
    main()