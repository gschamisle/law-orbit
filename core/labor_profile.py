"""Declared labor scope; discovery must verify every current name and authority."""
from core.fsc_collection import norm

FIXED='기간제 및 단시간근로자 보호 등에 관한 법률'
DISPATCH='파견근로자 보호 등에 관한 법률'
EQUALITY='남녀고용평등과 일ㆍ가정 양립 지원에 관한 법률'
BASES=('근로기준법',FIXED,DISPATCH,'최저임금법','근로자퇴직급여 보장법',
       EQUALITY,'노동위원회법','노동조합 및 노동관계조정법','임금채권보장법','근로자참여 및 협력증진에 관한 법률')
INSPECTOR_RULE='노동감독관 집무규정'
RULES=(INSPECTOR_RULE,'노동위원회규칙','통상임금 산정지침','평균임금산정 특례 고시',
       '고용노동관계법 위반자에 대한 과태료 부과·징수업무에 관한 예규')
PROFILE=dict(title='고용·노동',authorities=('고용노동부','중앙노동위원회','노동위원회'),
    statutes=tuple(n+s for n in BASES for s in ('',' 시행령',' 시행규칙')),
    required=BASES+('근로기준법 시행령',FIXED+' 시행령',DISPATCH+' 시행령'),
    law_queries=('근로기준','기간제','파견근로자','최저임금','근로자퇴직급여','남녀고용평등',
                 '노동위원회','노동조합','임금채권','근로자참여'),
    rule_queries=(INSPECTOR_RULE,'노동위원회규칙','통상임금','평균임금','고용노동관계법'),
    rules=RULES,required_rules=(INSPECTOR_RULE,'노동위원회규칙'),
    sectors={'all':'전체 연결','scope':'적용범위·근로계약','hours':'근로시간·휴가',
             'wages':'임금·퇴직급여','fixed':'기간제·파견','equality':'차별·일가정 양립',
             'remedy':'해고·권리구제','collective':'노사관계'},
    keywords={'scope':('적용범위','근로계약','근로조건','단시간','취업규칙'),
              'hours':('근로시간','휴게','휴일','휴가','연장근로','야간근로','선택적','탄력적'),
              'wages':('임금','급여','퇴직','체불','대지급금'),
              'fixed':('기간제','단시간','파견','사용사업주'),
              'equality':('차별','성희롱','남녀','모성','육아','출산','가족돌봄'),
              'remedy':('해고','구제','시정','노동위원회','근로감독','노동감독','징계','부당노동'),
              'collective':('노동조합','단체협약','단체교섭','노동쟁의','노사협의','근로자참여')},
    default='근로기준법',purpose='근로기준법·기간제법에서 출발해 하위법령과 임금·퇴직·파견·차별시정의 인용 근거를 함께 읽습니다.',
    limitations=[
        '근로기준·비정규직·임금·일가정 양립·노사관계의 선정 법령과 규정입니다. 고용노동부 전체 소관 법령을 수집한 것은 아닙니다. 고용보험·고용지원사업·산업안전·산재보험은 이번 범위 밖입니다.',
        '근로자성·갱신기대권·통상임금·해고 정당성·차별 비교대상은 판례·행정해석과 사실관계 검토가 필요합니다. 개인별 권리나 법 위반 여부를 자동 판정하지 않습니다.',
        '별표의 제목과 관련 조문 연결은 포함하지만 적용범위 표·파견 허용업무 표·계산표 본문은 미분석입니다. 별표의 적용 요건은 공식 원문을 확인하세요.',
        '시행예정 판본은 현행 지도와 구분합니다. 단체협약·취업규칙·사내규정·개별 사건의 판정례는 미수집입니다.'],
    companion_sources=[{'title':'고용노동부 공식 법령·행정해석 자료','url':'https://www.moel.go.kr/info/main.do'},
                       {'title':'중앙노동위원회 · 판정·조정 사례 확인','url':'https://www.nlrc.go.kr/'}],
    cases=(('근로기준법','11','근로기준법의 적용 범위를 어디서 확인하나?','시행령과 적용범위 별표의 공식 근거를 확인합니다. 사업장별 적용 여부를 자동 판정하지 않습니다.'),
           ('근로기준법','60','연차휴가는 어떤 조문과 연결되나?','연차 조문과 수집한 시행령·파견 관련 인용을 함께 읽습니다.'),
           (FIXED,'4','기간제 사용기간의 예외는 어디에 있나?','사용기간 조문을 인용하는 시행령의 예외 규정을 확인합니다.'),
           (FIXED,'9','차별시정 절차는 어떤 법에 연결되나?','노동위원회법·파견법과 신청·시정절차의 명시적 인용을 확인합니다.'),
           ('근로기준법','28','부당해고 구제절차의 근거는?','법률·시행령·노동위원회규칙의 연결을 읽습니다. 해고의 정당성 판단은 별도 검토가 필요합니다.')))

def article_tags(name,article):
    """Explicit anchors supplement text tags; these are navigation, not applicability."""
    anchors={('근로기준법','11'):['scope'],('근로기준법','17'):['scope'],
             ('근로기준법','23'):['remedy'],('근로기준법','28'):['remedy'],
             ('근로기준법','50'):['hours'],('근로기준법','60'):['hours'],
             (FIXED,'4'):['fixed'],(FIXED,'8'):['fixed','equality'],
             (FIXED,'9'):['fixed','equality','remedy'],(FIXED,'17'):['scope','fixed']}
    return next((v for (n,j),v in anchors.items() if norm(name)==norm(n) and article['jo']==j),[])
