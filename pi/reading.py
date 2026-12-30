"""Local portrait geometry and illustrated daily readings."""

import hashlib
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

ASSETS = Path(__file__).resolve().parent / "assets"
MODEL_SHA = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
TOPICS = ("오늘의 운", "인연운", "일과 공부")
READING_SECONDS = 5.4


def reading_part(elapsed):
    return min(2, max(0, int(elapsed * 3 / READING_SECONDS)))


# Four features, each with three ranges. Rows are grouped by the selected topic.
# Each story pairs its own punchline with a situation, action and caution.
STORIES = (
    (
        (
            "깨알 횡재상",
            "작은 글씨에서 돈 냄새가 나오. 영수증 맨 밑을 보시오. 거기 아이스크림이 한 개 숨어 있소.",
            "계산하고 영수증을 구길 때",
            "맨 아래 쿠폰의 날짜부터 확인하시오.",
            "천 원 아끼려다 옆에 있는 케이크까지 사면 졌소.",
        ),
        (
            "일 더하기 일상",
            "하나를 사면 하나가 더 보이오. 우유 두 팩을 들고 와도 냉장고 자리는 하나요.",
            "편의점 냉장고 앞",
            "하나 더 받으면 누구랑 나눌지 먼저 정하시오.",
            "유통기한이 귀하보다 부지런하오.",
        ),
        (
            "옆자리 명당상",
            "정면엔 만석이라 쓰였는데 왼쪽 구석에 콘센트 딸린 한 자리가 보이는구려.",
            "카페 문을 열고 돌아서려는 순간",
            "계산대 옆 기둥 뒤까지 딱 한 번만 보시오.",
            "빈자리 위에 가방이 있다면 가방이 먼저 왔소.",
        ),
        (
            "첫 냄새에 홀릴 상",
            "빵이 나오기도 전에 귀하의 코가 번호표를 뽑았소. 지갑은 아직 동의한 적이 없소.",
            "빵집 앞을 지나갈 때",
            "제일 먼저 냄새가 난 빵 한 개만 골라 보시오.",
            "집게를 들고 한 바퀴 더 돌면 가족 행사 분량이오.",
        ),
        (
            "반반의 달인상",
            "두 갈래 운이 코끝에서 정확히 만나는구려. 오늘 짬짜면을 발명한 분께 절하시오.",
            "두 메뉴가 끝까지 비길 때",
            "둘이 다른 걸 시켜 첫 젓가락부터 바꿔 보시오.",
            "혼자 두 그릇을 시키는 건 반반이 아니오.",
        ),
        (
            "동전 발굴상",
            "재물이 발밑에 있소. 소파 밑을 보시오. 찾던 동전과 작년에 잃어버린 콩 한 알이 나오.",
            "청소기를 꺼냈을 때",
            "가구 밑을 휴대폰 불빛으로 먼저 비춰 보시오.",
            "발견한 콩은 먹지 마시오. 묵은 복이오.",
        ),
        (
            "마지막 한입상",
            "한입만 달라는 말에 신뢰가 실리는 상이오. 시험대는 오늘 저녁 남의 돈가스요.",
            "옆 사람 음식이 더 맛있어 보일 때",
            "내 접시에서 가장 좋은 조각부터 건네시오.",
            "한입의 크기는 반드시 상대방이 정하게 하시오.",
        ),
        (
            "한 봉지 두 집 살림상",
            "입은 하나인데 간식 운은 둘이오. 과자 봉지를 뜯는 순간, 방금 밥 먹었다던 귀인이 나타나오.",
            "봉지를 뜯는 순간",
            "옆 사람 몫을 미리 작은 컵에 덜어 두시오.",
            "봉지째 건넸다가 빈 봉지만 돌아올 수 있소.",
        ),
        (
            "시식 코너 귀빈상",
            "입구는 넓은데 복이 이쑤시개에 꽂혀 들어오오. 오늘 마트에서 만두 한 알 얻어먹을 팔자요.",
            "장 보러 가서 고소한 냄새가 날 때",
            "낯선 맛 하나를 골라 천천히 먹어 보시오.",
            "시식 두 바퀴째엔 직원분도 귀하의 관상을 아시오.",
        ),
        (
            "초단타 외출상",
            "눈앞에 보인 가게를 입으로 말하기도 전에 도착할 상이오. 집 앞 삼백 미터에 복이 있소.",
            "멀리 갈 기운은 없고 심심할 때",
            "가장 가까운 골목을 평소와 반대로 걸어 보시오.",
            "슬리퍼로 출발했으면 등산로까지 가진 마시오.",
        ),
        (
            "신호등 대길상",
            "눈과 입 사이에 횡단보도 하나 놓으면 딱이오. 오늘은 기다린 만큼 길이 시원하게 열리겠소.",
            "약속에 조금 일찍 도착했을 때",
            "남은 오 분 동안 주변 가게 이름 세 개를 읽어 보시오.",
            "길 건너며 읽다가는 도사도 못 도와주오.",
        ),
        (
            "한 정거장 더 갈 상",
            "복이 귀하보다 한 정거장 늦게 내린다오. 차창 밖에 처음 보는 가게가 반짝일 것이오.",
            "평소 타던 버스 창가에서",
            "다음에 가 볼 곳 하나만 지도에 표시하시오.",
            "내릴 곳을 놓쳐서 강제로 답사하진 마시오.",
        ),
    ),
    (
        (
            "한 글자에 설렐 상",
            "평소엔 ‘응’이던 이가 오늘은 ‘응응’이라 보낼 수 있소. 경사요. 청첩장은 아직 접어 두시오.",
            "평소보다 긴 답장이 왔을 때",
            "그 말에서 궁금한 것 하나만 더 물어보시오.",
            "친구 다섯 명을 불러 문장 해석 회의를 열지 마시오.",
        ),
        (
            "맞장구 장원상",
            "말이 오고 가는 속도가 탁구 같소. 오늘은 ‘나도’ 한마디 뒤에 뜻밖의 공통점이 딸려 오겠소.",
            "서로 같은 걸 좋아한다는 걸 알았을 때",
            "왜 좋아하게 됐는지 각자 한 장면씩 나눠 보시오.",
            "상대의 첫 소절에 귀하의 자서전을 얹지 마시오.",
        ),
        (
            "옆 테이블 인연상",
            "정면의 소개팅보다 옆자리에서 나온 한마디에 귀가 번쩍 뜨일 상이오. 취향이 먼저 인사하오.",
            "여럿이 앉은 자리 끝에서",
            "조용히 있던 사람에게 방금 얘기한 취미를 물어보시오.",
            "남의 테이블에 의자부터 끌고 가진 마시오.",
        ),
        (
            "약속을 먼저 맡을 상",
            "상대가 ‘언제 밥 한번’의 ‘언’만 꺼냈는데 벌써 고깃집 후드 냄새가 나겠소.",
            "막연한 약속이 나왔을 때",
            "‘목요일 저녁이랑 토요일 점심 중 언제가 좋아?’ 해 보시오.",
            "대답 오기 전에 단체석부터 잡지 마시오.",
        ),
        (
            "중간역 중매상",
            "두 사람 사이 딱 중간에 작은 사건이 있소. 환승역에서 만난 둘이 환승을 깜빡할지도 모르오.",
            "어디서 볼지 결정을 못 했을 때",
            "두 사람의 이동 시간이 비슷한 역의 빵집을 골라 보시오.",
            "지도에서 정확히 반을 찍으면 강 한가운데일 수도 있소.",
        ),
        (
            "밥친구 소환상",
            "마음보다 숟가락이 한발 앞서 나왔소. ‘보고 싶다’가 어렵거든 ‘국밥?’ 두 글자가 있소.",
            "퇴근 무렵 배가 고파질 때",
            "전에 같이 맛있게 먹었던 집 사진을 한 장 보내시오.",
            "메뉴판만 보내면 배달 주문으로 알아듣소.",
        ),
        (
            "귓속말 귀인상",
            "오늘은 대단한 고백보다 작은 한마디가 오래 남겠소. ‘그거 네 생각나서 샀어’ 정도면 충분하오.",
            "상대가 좋아하는 과자를 봤을 때",
            "한 봉지에 왜 생각났는지 한 줄만 붙이시오.",
            "영수증까지 붙이면 청구서요.",
        ),
        (
            "둘만 아는 농담상",
            "딱 두 사람이 웃을 만한 농담이 돌아올 상이오. 남들은 몰라도 그분은 첫 글자부터 웃소.",
            "옛날 사진을 넘기다가 멈췄을 때",
            "그날 둘이 붙였던 별명을 제목으로 보내 보시오.",
            "단체방인지 개인방인지 먼저 살피시오.",
        ),
        (
            "웃다가 약속 잡힐 상",
            "귀하의 웃음은 좌석을 두 칸 차지하오. 옆자리에 앉을 분을 직접 초대해도 좋겠소.",
            "같이 웃을 만한 영상을 봤을 때",
            "하나만 보내고 ‘다음엔 이거 같이 보자’ 해 보시오.",
            "열두 편을 보내면 인연도 숙제를 미루오.",
        ),
        (
            "답장 속도위반상",
            "눈이 읽자마자 입에서 대답이 튀어나오는구려. 오늘은 상대가 두 번째 말풍선을 쓰고 있소.",
            "채팅창에 ‘근데’가 떴을 때",
            "한 호흡 기다렸다가 마지막 문장에 답하시오.",
            "‘근데’만 보고 먼저 사과하면 사연이 새로 생기오.",
        ),
        (
            "산책 두 바퀴상",
            "한 바퀴엔 날씨 얘기, 두 바퀴엔 진짜 얘기가 나올 상이오. 벤치가 증인으로 서겠소.",
            "헤어지기엔 조금 이른 저녁",
            "‘저기 모퉁이까지만 더 걸을까?’ 하고 물어보시오.",
            "한 바퀴 더 걷자며 둘레길 완주 코스를 꺼내지 마시오.",
        ),
        (
            "늦게 터질 농담상",
            "아까 들은 말이 집에 가는 길에야 웃길 상이오. 덕분에 연락할 명분이 하나 생겼소.",
            "헤어진 뒤 버스에 앉았을 때",
            "‘아까 그 말 이제 이해했어’ 하고 그 장면을 짚어 보시오.",
            "설명을 요구하는 순간 농담의 수명이 끝나오.",
        ),
    ),
    (
        (
            "오타 잡는 매의 상",
            "모두가 박수 칠 때 혼자 날짜가 작년임을 발견할 상이오. 오늘 귀하가 현수막 한 장을 살리겠소.",
            "파일을 전송하기 직전",
            "이름과 날짜와 단위를 뒤에서부터 한 번 읽으시오.",
            "본문보다 파일명에 더 큰 오타가 숨어 있소.",
        ),
        (
            "비교표 장원상",
            "두 안의 장단점이 나란히 보이는구려. 그런데 세 번째 안을 열면 해가 지오.",
            "후보가 둘로 좁혀졌을 때",
            "둘 중 지금 당장 시험해 볼 수 있는 쪽을 십 분 써 보시오.",
            "비교표 꾸미려고 색상표부터 열지 마시오.",
        ),
        (
            "두 창 띄울 상",
            "왼쪽엔 자료, 오른쪽엔 원고가 들어갈 상이오. 그 사이로 영상 하나가 비집고 들어오려 하오.",
            "검색을 시작하기 직전",
            "왼쪽 자료에서 근거 한 줄을 골라 오른쪽에 옮기시오.",
            "추천 영상의 ‘관련’이 귀하의 과제와 관련 있진 않소.",
        ),
        (
            "마감 냄새 맡는 상",
            "아직 아무도 재촉하지 않는데 벌써 마감의 탄 냄새가 나오. 지금 저장하면 미래의 귀하가 절하오.",
            "일정표를 처음 열었을 때",
            "제출 시각보다 한 시간 앞에 파일 확인 알림을 두시오.",
            "알림 끄기를 완료 처리로 착각하지 마시오.",
        ),
        (
            "중간 저장 대길상",
            "진도 절반에 복이 몰렸소. 여기서 저장하면 나중에 ‘그 전 버전 있나요’가 반갑게 들리오.",
            "초안의 절반이 찼을 때",
            "날짜를 붙여 사본을 남기고 한 명에게만 먼저 보여 주시오.",
            "최종의 사본의 진짜최종은 가문을 세우오.",
        ),
        (
            "아랫줄에 답 있을 상",
            "코끝이 자꾸 아래를 가리키는 이유가 있소. 문제의 조건이 맨 끝 줄에 쪼그려 앉아 있소.",
            "같은 계산이 두 번 어긋났을 때",
            "마지막 문장과 각주에 밑줄을 긋고 조건을 다시 적으시오.",
            "해설만 베끼면 내일 또 똑같이 놀라오.",
        ),
        (
            "한 줄 요약상",
            "긴 보고서가 귀하의 입을 통과하면 한 줄만 남겠소. 듣는 분의 다음 일정이 살아났소.",
            "발표 첫 장을 만들 때",
            "결론부터 열다섯 글자로 적고 그다음에 근거를 붙이시오.",
            "제목을 ‘개요’라고 쓰면 그 한 줄이 도망가오.",
        ),
        (
            "질문 하나로 될 상",
            "질문 하나와 대답 하나가 딱 맞물리는 날이오. 사흘 묵은 문제가 옆자리에서 풀리겠소.",
            "막힌 부분을 설명할 때",
            "해 본 방법 두 개를 말한 뒤 딱 한 지점만 물어보시오.",
            "‘다 안 돼요’는 듣는 분도 같이 안 되오.",
        ),
        (
            "발표장 접수상",
            "입이 먼저 무대에 올라갔소. 자료가 늦게 떠도 첫 문장으로 삼십 초는 벌 수 있겠소.",
            "발표 자료를 열기 직전",
            "화면을 끄고 첫 두 문장을 소리 내 말해 보시오.",
            "서론에서 박수받고 결론을 잊지 마시오.",
        ),
        (
            "일단 시제품상",
            "눈에 들어온 생각이 바로 입으로 튀어나오오. 설명하는 동안 종이로 하나 만들 수 있겠소.",
            "아이디어를 말하고 싶어질 때",
            "종이 한 장에 그려 옆 사람에게 쓰는 법을 물어보시오.",
            "완성 전에 프로젝트 이름 공모전부터 열지 마시오.",
        ),
        (
            "정시 퇴근 후보상",
            "할 일과 할 말이 오늘은 보폭을 맞췄소. 다만 퇴근 오 분 전 ‘잠깐’이라는 복병이 있소.",
            "마지막 작업을 끝냈을 때",
            "한 일과 내일 할 일을 한 줄씩 남기고 창을 닫으시오.",
            "마지막으로 하나만 더 열면 내일을 오늘 살게 되오.",
        ),
        (
            "숙성형 명답상",
            "보고도 한참 뒤에 답이 익는 상이오. 샤워하다 떠오르면 수건부터 찾지 말고 세 번 외우시오.",
            "생각이 한자리에서 맴돌 때",
            "질문을 한 줄 적고 십 분 산책한 뒤 첫 답을 받아쓰시오.",
            "산책하다 새 과제를 주워 오진 마시오.",
        ),
    ),
)


# These are playful writing cues, not population norms. Each row is
# observation, then one punchline per topic, then lucky color and prop.
FEATURES = (
    (
        "두 눈이 옹기종기 모여",
        "쿠폰 뒷면도 읽을 기세요.",
        "답장 속 마침표도 보겠소.",
        "오타 하나도 못 달아나오.",
        "먹색",
        "돋보기",
    ),
    (
        "두 눈이 반 폭을 나눠 써",
        "덤 하나까지 짝을 맞추오.",
        "서로 눈 맞출 자리가 있소.",
        "비교할 두 칸이 생겼소.",
        "우유색",
        "쌍쌍바",
    ),
    (
        "눈 사이 여백이 넉넉해",
        "빈자리도 먼저 보이겠소.",
        "옆자리 인연도 시야에 드오.",
        "창 두 개가 나란히 뜨겠소.",
        "하늘색",
        "창가 자리",
    ),
    (
        "코끝이 중간보다 위라",
        "갓 구운 빵을 먼저 맡겠소.",
        "약속 냄새가 먼저 올라오오.",
        "마감 냄새가 벌써 나겠소.",
        "빵 껍질색",
        "종이봉투",
    ),
    (
        "코끝이 중간을 지켜",
        "반반 메뉴가 길하겠소.",
        "중간 지점에서 복이 트이오.",
        "중간 저장에 복이 있소.",
        "반숙 노랑",
        "동전 한 닢",
    ),
    (
        "코끝이 입 쪽에 내려와",
        "바닥에 떨어진 복도 보겠소.",
        "밥 약속이 입 앞까지 왔소.",
        "각주에 숨은 답을 찾겠소.",
        "고추장색",
        "빨간 펜",
    ),
    (
        "입꼬리 사이가 아담해",
        "한입만 해도 믿어 주겠소.",
        "작은 귓속말이 멀리 가오.",
        "세 줄도 한 줄로 줄이겠소.",
        "연분홍",
        "작은 스푼",
    ),
    (
        "입 너비가 눈 간격과 비슷해",
        "둘이 나누면 딱 맞겠소.",
        "둘만 아는 농담이 익었소.",
        "묻고 답할 틈이 딱 맞소.",
        "귤색",
        "이어폰 한 쌍",
    ),
    (
        "입매가 넓게 펼쳐져",
        "시식 코너에서 환영하겠소.",
        "웃음이 옆자리까지 닿겠소.",
        "맨 뒷줄까지 말이 닿겠소.",
        "앵두색",
        "확성기",
    ),
    (
        "눈에서 입까지 지름길",
        "본 김에 바로 가시오.",
        "읽자마자 답이 튀어나오오.",
        "그 자리에서 그려 보시오.",
        "연두색",
        "운동화",
    ),
    (
        "눈과 입 사이 한 걸음",
        "신호 한 번 기다리시오.",
        "산책 한 바퀴가 딱이오.",
        "정시에 마칠 각이오.",
        "청록색",
        "손목시계",
    ),
    (
        "눈에서 입까지 먼 길",
        "한 정거장 더 살펴보시오.",
        "농담이 천천히 익겠소.",
        "명답이 숙성되고 있소.",
        "남색",
        "메모지",
    ),
)


class Detector:
    def __init__(self):
        path = ASSETS / "yunet.onnx"
        if hashlib.sha256(path.read_bytes()).hexdigest() != MODEL_SHA:
            raise ValueError("YuNet 파일 검증 실패")
        cv2.setNumThreads(2)
        self.model = cv2.FaceDetectorYN.create(str(path), "", (384, 288), 0.76, 0.3, 100)

    def inspect(self, bgr, *, mirror=True):
        # Detect on the displayed frame so the overlay and print crop share its coordinates.
        frame = cv2.resize(bgr, (640, 480))
        if mirror:
            frame = cv2.flip(frame, 1)
        _, rows = self.model.detect(cv2.resize(frame, (384, 288)))
        photo = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        if rows is None:
            return photo, None, "얼굴을 원 안에 맞춰 주세요"
        if len(rows) > 1:
            return photo, None, "한 분만 화면에 남아 주세요"
        face = rows[0][:14].copy() / 0.6
        x, y, w, h = face[:4]
        left, right, nose, _, _ = face[4:].reshape(5, 2)
        if h < 145:
            return photo, None, "조금 더 가까이 와 주세요"
        if h > 365 or y < 12 or y + h > 468:
            return photo, None, "조금 뒤로 물러나 주세요"
        if abs(x + w / 2 - 320) > 66 or abs(y + h / 2 - 240) > 62:
            return photo, None, "화면 가운데로 옮겨 주세요"
        if abs(left[1] - right[1]) > w * 0.12 or abs(nose[0] - (left[0] + right[0]) / 2) > w * 0.17:
            return photo, None, "정면을 바라봐 주세요"
        gray = cv2.cvtColor(frame[int(y) : int(y + h), int(x) : int(x + w)], cv2.COLOR_BGR2GRAY)
        if not gray.size or gray.mean() < 38 or gray.mean() > 232:
            return photo, None, "얼굴에 고른 빛이 필요해요"
        if cv2.Laplacian(gray, cv2.CV_64F).var() < 12:
            return photo, None, "잠시 움직임을 멈춰 주세요"
        return photo, face, "준비됐어요"


@dataclass(frozen=True)
class Letter:
    day: str
    topic: str
    title: str
    symbol: str
    color: str
    charm: str
    body: str
    details: tuple
    portrait: Image.Image
    measurements: tuple
    advice: tuple
    lead_text: str


def read_face(photo, face, topic, day=None, recent=()):
    day = day or date.today()
    x, y, width, height = face[:4]
    a, b, nose, c, d = face[4:].reshape(5, 2)
    eyes = (a + b) / 2
    mouth = (c + d) / 2
    eye_vector = b - a
    eye_gap = max(1.0, float(np.linalg.norm(eye_vector)))
    # Project onto the eye line and its perpendicular to compensate for head roll.
    horizontal = eye_vector / eye_gap
    down = np.array([-horizontal[1], horizontal[0]])
    drop = max(1.0, float((mouth - eyes) @ down))
    ratios = (
        eye_gap / width,
        float((nose - eyes) @ down) / drop,
        float((d - c) @ horizontal) / eye_gap,
        drop / eye_gap,
    )
    values = tuple(round(100 * r) for r in ratios)
    centers = (46, 55, 84, 98)
    bands = (2, 3, 6, 7)
    offsets = tuple((v - mid) / span for v, mid, span in zip(values, centers, bands))
    codes = [3 * i + (0 if v < -1 else 2 if v > 1 else 1) for i, v in enumerate(offsets)]
    # Every candidate is supported by this capture. Vary the lead without
    # retaining participant measurements or images across sessions.
    priority = sorted(
        range(4), key=lambda i: (abs(offsets[i]), (i + day.toordinal() + topic) % 4), reverse=True
    )

    def recent_rank(i):
        title = STORIES[topic][codes[i]][0]
        return recent.index(title) if title in recent else len(recent)

    lead = max(priority, key=recent_rank)
    title, story, occasion, action, caution = STORIES[topic][codes[lead]]
    features = [FEATURES[code] for code in codes]
    details = tuple(
        (name, row[0], row[1 + topic]) for name, row in zip(("눈", "코", "입", "비율"), features)
    )
    measurements = (
        f"두 눈 중심 간격은 얼굴 폭의 {values[0]}%",
        f"눈과 입 사이에서 코끝은 {values[1]}% 지점",
        f"입꼬리 사이 폭은 두 눈 간격의 {values[2]}%",
        f"눈높이에서 입까지 거리는 눈 간격의 {values[3]}%",
    )
    lead_text = (
        f"두 눈 간격이 얼굴 폭의 {values[0]}%",
        f"코끝이 눈에서 입까지 {values[1]}% 지점",
        f"입 너비가 두 눈 간격의 {values[2]}%",
        f"눈과 입 거리가 두 눈 간격의 {values[3]}%",
    )[lead]
    color, charm = features[lead][-2:]
    symbol = ("눈 간격", "코끝 위치", "입 너비", "눈과 입")[lead]

    side = int(min(480, height * 1.54))
    top = max(0, min(480 - side, int(y + height * 0.45 - side / 2)))
    start = max(0, min(640 - side, int(x + width / 2 - side / 2)))
    crop = photo.crop((start, top, start + side, top + side)).convert("L")
    return Letter(
        day.strftime("%Y.%m.%d"),
        TOPICS[topic],
        title,
        symbol,
        color,
        charm,
        story,
        details,
        ImageOps.autocontrast(crop, cutoff=2),
        measurements,
        (occasion, action, caution),
        lead_text,
    )
