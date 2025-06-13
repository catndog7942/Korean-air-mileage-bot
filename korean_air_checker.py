import requests
import json
import time
import yaml
import logging
import os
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

def check_seat_availability(session_cookies: dict, search_info: dict) -> bool:
    """
    API를 직접 호출하여 마일리지 좌석을 검색하고 결과를 반환합니다.
    기존 함수명과 시그니처 유지 (driver 대신 session_cookies 사용)
    """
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
        
        # 요청 헤더 (실제 브라우저에서 캡처한 헤더들 사용)
        headers = {
            "accept": "application/json",
            "accept-encoding": "gzip, deflate, br, zstd",
            "accept-language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
            "channel": "pc",
            "content-type": "application/json",
            "origin": "https://www.koreanair.com",
            "referer": "https://www.koreanair.com/booking/select-award-flight/departure",
            "sec-ch-ua": '"Google Chrome";v="137", "Chromium";v="137", "Not/A)Brand";v="24"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
            "x-queueit-ajaxpageurl": "https%3A%2F%2Fwww.koreanair.com%2Fbooking%2Fselect-award-flight%2Fdeparture"
        }
        
        # 요청 데이터 구성
        payload = {
            "commercialFareFamilies": ["KEBONUSALL"],
            "currency": "",
            "sta": False,
            "segmentList": [
                {
                    "departureDate": dep_date_str.replace('-', ''),  # YYYYMMDD 형식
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
        
        # API 요청
        response = requests.post(
            url,
            headers=headers,
            cookies=session_cookies,
            json=payload,
            timeout=DEFAULT_TIMEOUT
        )
        
        logging.info(f"응답 상태 코드: {response.status_code}")
        
        if response.status_code == 200:
            try:
                result = response.json()
                logging.info("API 응답 성공!")
                logging.debug(f"응답 내용: {json.dumps(result, indent=2, ensure_ascii=False)}")
                
                # 좌석 가용성 확인 (응답 구조에 따라 수정 필요)
                # 실제 응답을 보고 이 부분을 수정해야 합니다
                if result and isinstance(result, dict):
                    # 예시 로직 - 실제 응답 구조에 따라 수정 필요
                    if 'data' in result or 'segments' in result or 'flights' in result:
                        # 응답에 데이터가 있으면 좌석이 있다고 가정
                        # TODO: 실제 응답을 보고 정확한 판단 로직 구현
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

def get_session_cookies_from_browser():
    """
    브라우저에서 수동으로 복사한 쿠키를 반환합니다.
    """
    cookies = {
        "T": "%7B%22access_token%22%3A%22eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiIxMjE1MTkxNTk5NzIiLCJqdGkiOiJmMzBmNjc4Mi00NTY5LTQ0NDEtYWFiYS0xNGMxYzAyYTNjN2UiLCJpYXQiOjE3NDk3MTY4NzUsImV4cCI6MTc0OTcxOTI3NSwic2NvcGUiOiJhY2Nlc3MiLCJhdXRob3JpdGllcyI6W10sInBheWxvYWQiOnt9fQ.VyWcjgJY5465GsRhiG_4s89f0_kn-D2YhuHNe0tziL1G_d5fyiOMuEcWyHZw3uoml58X_xg8PTNgO40aty5ILOqo5_zZ9pBO_sfgx_8_hiH1zNhyHAvNWmjpEDPl4eZw1vpELoEAWRYsfbjQ-2log_n7aV8_rjNKyP6B8Dv65WNH7s0EXfJZZYQsplcMWboyT5f8EaBHiWOzSTuuc5IDcZTiJJoiH7RYFG9PKSUito1PQjj1aeiCIQNFJlGKS3J8KQoQVZaBso2y2M5er_EFXM1gx4DGG2NCp-9N3q8iWxCMOl46_HNtNkM-DqMI_X-d0mIOypqqPZplq4cjc9fWHw%22%2C%22refresh_token%22%3A%22%22%2C%22expires_in%22%3A2400000%7D",
        "_abck": "1DDB0156D728931508AAB7636DBD0C5F~0~YAAQDdojF52nHWGXAQAAeLpAYw4i5HNtd7lACrBhZtNfRD7qwbAUAm84nHbxhxeM42T3Te3uswtQOyaRxqbTxuw2p7J0Pl5nvD7yvFFGZ2hwpiSfYot1daMwnygUpQQ+1mgAaXoIOKVIOHOGsqwX3WTD5TGXHstQJ+8i92tQlzuHM7fGYUcNXolq4A4tAb5F4L0OSr9CSohrh+iBY/c76HZQbBfQ4NiOKAVRsLmVm09F83N3Gmn2HWycuBWa0WqwFRJGmcXP5iOsiR88yLsn0uaDN9OjexlyIDvqYbUH0YTuKy5NJz16bYm+90Ccsap62Rkk4Eg0dIwdkUtdWoaq+7thEYUA++G9jD2v9/C9Xo0TDml9dnGSe53Iw29Xw3h2aQUbru6p2+mTnbIj7ZeRs8DiX/7km0aCwcru97gByuF2m1hgJTKEz46FSHVcOUPK1pMorWZp3xWIiRs5SianOWVxc+CnwYsshu8TzbejnGYV0m82Ru8NE61Wx3f5FYPByLMaYQCEJRMb3jrrIVF79zUKFkt4AqlB5TflNJO/dG0QytMHuNum/nfAoxrkYR2+SIz2JXioEZHTeYUznZ4BlEQYeBNJm3Tw3nHi2dFbZ8ke6ytiYrKwEzdCbEfnG0XK8wSjEFGoDs6uMj8cSUChGOk2056b4x5OQj9zGG+6SCKPuyBYyWbagSRQzI9l7SWjUtFF1LtgGXY6klLrAHZMfV6ou178i99Bo0f2Z1QEFGPRnT5LQY3hNNRJ04SvnzBvom05iFn6uy4a8/J/wIu2SvT5+rikfm1j7b0PEcQ76Q18cChyjfhm61LXE8oA1XniRqF6wHbjQcHfYbafl9qhm2uef81nF5CGAjRDpIK+C0Dz9hdXaKKlyuWAU5Lf2X8w6KYsgrysO1rvXC+Qbk5BW3dbj0nMuAGDxGefkbqVcBYC74qzuWeyg+8OzKVlqow=~-1~-1~-1",
        "_fbp": "fb.1.1749603267653.732388816715902690",
        "_ga": "GA1.1.919337427.1749603270",
        "_ga_YSSH8WPXW5": "GS2.1.s1749715209$o7$g1$t1749716825$j60$l0$h0",
        "_gcl_au": "1.1.448641756.1749603270",
        "aa_login_type": "normal",
        "ak_bmsc": "A418D21631786656C4BCD8547ADA351A~000000000000000000000000000000~YAAQDNojF8p+vU+XAQAAQ1MnYxzFYGTr3+QIOXNEPHWoge5s61P03lViVQhE8gwmeK1BCIr/KlZ21tlzhCTLy9uB2sNstjwQJ6Nk739OUTCGVe6e82murLx0lZ86yKC8mUz1cSx9DW4++4hyrSPoMdqTRVEJAzAe+WEmhKmOK7kMeDMTCxmJNhoarNQfHh7UQQ6BU/v3TS6TTnVV7wamanwzvXj9Ho0ygxE2AcGGc7alLTaMoUxVfSl8Y7bovKH67BFReUZM5Hl0RrkHAu1x2+/AaL9Dkubaj5zlPbSoDEy/U63dMpai8TBl88+F7F5t0ZWnaNwnwm/3Y1sFH4Dtajxb84d3NAbEDR/CGS9uiA9SDEtTZRf0XCFugRwqe1B1FwA32sMcg5AI9RCb59iKG+eqrIMs5Okne+sF/YHbfITk9RHE99JF0v0u3YLTLyujlw==",
        "AKA_A2": "A",
        "bm_lso": "0254529310E9B8E5EF6B8F92745F958A202D41AAF5529E074F0CCBC615462EFE~YAAQDNojF+t6vU+XAQAApU4nYwPijgE7kvvNKaxH5CSxbcGUNyLAYWVp5GgJUOlIkvvseuQVUd8kwEdVuryjrEG+X4yBNpnhm30i/YDlNpnb3UrJRs5pNJWkkIjZ2vLVdImQfOG5WJ8Hm/dRwS0J/NfbHaIachl1/pua8HtZ62YHEwCR0JdBagPE4b8cBoPTlKcDGG83MgBG4eD9ZUoZQCupqX/HfKNK4edPmKdHxjNS3ECvMzV85CASRfdxQb8Tu5CX5BjcI5FzRiS4O1fnrd+COvXySJepAyu3C+hQTcDSNxrFn9g+IHwgWPY+TWL1KzaMuW8ZJwUFxlXK+fr9Zw0ghWoanzGmkF+y4/hPGYdpNulJzKFbqJZve4Gug88NnEv8SMyEnf4Mbi7AczpLcA5J3M36e0DvecTGXcxrsN14cB4pfwz3aHopbaNH/mu9b8Mme5CmF1u56w6urx8gEA==^1749715212077",
        "bm_mi": "6939264483C481BA9B810CC1B1B70B77~YAAQDNojF+l6vU+XAQAApU4nYxyPc85ylh2VBfYvEIEnbMnXRskPvdkcbf3EdQ2+XxYnFKKtB3MT6G+V3udVB0l8P18aLpnKLfe+jf6oWnWsMPic5IFRYALa08guu9CJ/bizY//kprfanjkqrY/4CV5pTw0kGN9+Uh7JFZUL/HQp84/NsssBJZtYDX1Ho7QVsGEtpjXaF9X1YLsWpGDP9GBadtUzalj+B0VmV9w6PyrcHUBxppPDOFrh/t9Yjx8AAqn/8DmQBBIkP4uabi6zOhmrUkSZAKzmXjhzHFjODBx2SL8LxRuVfP0sLByLSgsM~1",
        "bm_s": "YAAQDdojF7LJCmGXAQAA1a4pYwPLXsy2v6Y0WHEjXqu8IUin8xqaaKmlUrGBwowtHo9Zd+ji5xigYWWo/MAH0MvhazjJ/zL3XDhWSwxZ2Cxb4Djr4pyyb7aDVOu4SGY1cJzb0B0CSEFGLkqHE3x1M3x6FelMgsnEnb4CxoPOutVTrhDblbQ9lyra3nkRy7WNK7slIlFDzwVFukAhMzRqykmTFPtX/G4tttJZxwXGYamb4Ucn5JjQRjMCsPrm1SuTAVqj8y75fQWhJp72N4cyKnLWw36abVbxsQZlh65hm6jJdYjDaXWYMykdjB7WHpc85B0Lj7uHd7y2RD92rRzZ4+udAmLKZ0z5jJeTALO6QOXuhMFztQy9nvBZGm+6aDEIUDEEA7/igcEQnOFMMLf0sx7S3CjQt36FYVj1SqjnUtoepZF8Eu71pNu+RO+6lW1YAX2sYVQmYQPxM8FrxwYpvfxvRrxa+2yJOHHsSKEVmE7Y8aldk70hWpDvdhjT1+VNM2bKXd9NKf9goDRZujP8GB4RtxNekyB7qpxOxyFHtmGa33oyxKZdbYmrqWxyauuqBrQf0kw2bQ==",
        "bm_so": "0254529310E9B8E5EF6B8F92745F958A202D41AAF5529E074F0CCBC615462EFE~YAAQDNojF+t6vU+XAQAApU4nYwPijgE7kvvNKaxH5CSxbcGUNyLAYWVp5GgJUOlIkvvseuQVUd8kwEdVuryjrEG+X4yBNpnhm30i/YDlNpnb3UrJRs5pNJWkkIjZ2vLVdImQfOG5WJ8Hm/dRwS0J/NfbHaIachl1/pua8HtZ62YHEwCR0JdBagPE4b8cBoPTlKcDGG83MgBG4eD9ZUoZQCupqX/HfKNK4edPmKdHxjNS3ECvMzV85CASRfdxQb8Tu5CX5BjcI5FzRiS4O1fnrd+COvXySJepAyu3C+hQTcDSNxrFn9g+IHwgWPY+TWL1KzaMuW8ZJwUFxlXK+fr9Zw0ghWoanzGmkF+y4/hPGYdpNulJzKFbqJZve4Gug88NnEv8SMyEnf4Mbi7AczpLcA5J3M36e0DvecTGXcxrsN14cB4pfwz3aHopbaNH/mu9b8Mme5CmF1u56w6urx8gEA=="
    }
    
    logging.info("브라우저 쿠키 로드 완료")
    return cookies

def create_sample_config():
    """샘플 설정 파일을 생성합니다. (기존과 동일하되 필요 필드 추가)"""
    sample_config = {
        'global_settings': {
            'delay_between_searches_seconds': [15, 30],
            'run_interval_minutes': 60
        },
        'searches': [
            {
                'enabled': True,
                'description': "뉴욕-인천 프레스티지 (2025.10.13)",
                'origin': "JFK",
                'destination': "ICN",
                'departure_date': "2025-10-13",
                'trip_type': "OW",  # OW(편도) 또는 RT(왕복)
                'return_date': "",  # 왕복인 경우만 입력
                'cabin_class': "prestige",  # 기존 호환성 유지
                'frequent_flyer_number': "",  # 실제 마일리지 번호 입력 필요
                'last_name': "",  # 실제 성 입력 필요
                'first_name': ""  # 실제 이름 입력 필요
            }
        ]
    }
    
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            yaml.dump(sample_config, f, allow_unicode=True, sort_keys=False, indent=2)
        logging.info(f"샘플 설정 파일 '{CONFIG_FILE}'을 생성했습니다.")
        print(f"\n✅ 샘플 설정 파일이 '{CONFIG_FILE}'에 생성되었습니다.")
        print("파일을 열어서 다음 정보들을 입력하세요:")
        print("1. 원하는 항공편 정보")
        print("2. frequent_flyer_number (마일리지 번호)")
        print("3. last_name, first_name (실제 이름)")
        print("4. 코드의 get_session_cookies_from_browser() 함수에 브라우저 쿠키 입력")
        print("\n그 후 다시 실행해주세요.\n")
    except Exception as e:
        logging.error(f"샘플 설정 파일 생성 실패: {e}")

def main():
    """메인 실행 함수 (기존 구조 유지)"""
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
        logging.critical("get_session_cookies_from_browser() 함수에 브라우저 쿠키를 입력해주세요.")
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
                        # 좌석 발견 시 알림 (기존과 동일)
                        title = "🎉 대한항공 마일리지 좌석 발견!"
                        message = f"항공편: {search_item['description']}\n"
                        message += f"경로: {search_item['origin']} → {search_item['destination']}\n"
                        message += f"날짜: {search_item['departure_date']}\n"
                        message += f"확인 시간: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
                        
                        send_telegram_alert(title, message)
                        logging.info(f"✅ 좌석 발견 알림 전송: {search_item['description']}")
                        
                        # 발견된 검색은 비활성화 (기존과 동일)
                        search_item['enabled'] = False
                        
                except Exception as e:
                    logging.error(f"'{search_item['description']}' 확인 중 오류: {e}")

                # 검색 간 지연 (기존과 동일)
                delay_range = global_settings.get('delay_between_searches_seconds', [15, 30])
                delay_time = time.sleep(delay_range[0]) if len(delay_range) == 1 else time.sleep(delay_range[0])

            # 설정 파일 업데이트 (기존과 동일)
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
    if not os.path.exists(CONFIG_FILE):
        setup_logging()
        create_sample_config()
    else:
        main()