import json
P='photo'; 
def fr(no,s,d,photo=()): return dict(no=no,service=s,destination=d,photo=list(photo))
N,L='narrow','large'
D=dict(
 schema='k20-displays/2',
 note='幕式の収録コマは、神領車両区の211系5000番台の設定表 (REFERENCES.md の T1) にある内容だけ。no は実車のコマ番号。photo は同じコマの実車写真で字形と間隔を直接確かめた窓の種類 (narrow=細長い幕、large=大型幕、front=前面)。空の配列は、内容は設定表で確認済み、文字と間隔は他のコマの実測値から組んだもの。',
 unconfirmed=dict(
  setTable='設定表は神領の他編成 (K3, K13, K116, H6) の調査。K20 本人の表ではない。',
  skippedFrames='収録していないコマは飛ばして巻く。実車はその間のコマも通過する。',
  rollSpeed='幕の巻取り速度は未確認。',
  sectionRapidLed='区間快速の3色LED表示は、211系5000番台の資料が見つかっていない。',
  composedFrames='photo が空のコマは、そのコマ自体の写真で未確認。'),
 default=dict(service='rapid',destination='tajimi',frontMode='service'),
 services=[
  dict(id='local',ja='普通',ref='前面: M1 (K1)、字形は U2。側面と LED は行先だけ (T1, H2)'),
  dict(id='rapid',ja='快速',ground='blue',led='kaisoku',ref='前面: S6 (K20 本人)、F1。側面: H2。LED: L1'),
  dict(id='section-rapid',ja='区間快速',ground='green',led=None,ref='前面: F1。側面: H2 (亀山)。LED は未確認'),
  dict(id='deadhead',ja='回送',ref='側面: H2。LED: L1。前面の文字の大きさは未確認')],
 destinations=[
  dict(id='nagoya',ja='名古屋',latin='Nagoya'),dict(id='jinryo',ja='神領',latin='Jinryō'),dict(id='kozoji',ja='高蔵寺',latin='Kōzōji'),dict(id='tajimi',ja='多治見',latin='Tajimi'),
  dict(id='tokishi',ja='土岐市',latin='Tokishi'),dict(id='mizunami',ja='瑞浪',latin='Mizunami'),dict(id='nakatsugawa',ja='中津川',latin='Nakatsugawa'),dict(id='setoguchi',ja='高蔵寺▶瀬戸口',front='瀬戸口',latin='Setoguchi'),
  dict(id='kuwana',ja='桑名',latin='Kuwana'),dict(id='yokkaichi',ja='四日市',latin='Yokkaichi'),dict(id='kameyama',ja='亀山',latin='Kameyama')],
 colors=dict(
  note='reflect = 外光で見える印刷の色、glow = 裏から照らしたときの色。H2 と F1 の写真で実測した傾向から決めた値。',
  reflect=dict(paper='#e6e7da',ink='#25335a',blue='#1a549b',green='#4b9126',white='#eceee6',frontPaper='#dde3da',frontInk='#2a3a62',frontBlue='#1768b9',frontGreen='#4f9e2e',frontWhite='#f0f0ec'),
  glow=dict(paper='#fffdf2',ink='#1f3f7c',blue='#0a5ec6',green='#4fa10c',white='#fdfdf6',frontPaper='#fbfdf6',frontInk='#1f4a96',frontBlue='#0f6fd2',frontGreen='#55b01c',frontWhite='#fdfdf8')),
 roll=dict(framesPerSecond=1.4,
  side=[fr(1,'deadhead',None,(N,L)),fr(20,'local','nagoya',(N,L)),fr(27,'local','jinryo',(N,)),fr(28,'local','kozoji',(N,L)),fr(29,'local','tajimi',(N,L)),fr(30,'local','tokishi',(N,L)),fr(31,'local','mizunami',(N,L)),fr(33,'local','nakatsugawa',(N,L)),
   fr(39,'rapid','tajimi',(N,L)),fr(40,'rapid','tokishi'),fr(41,'local','kuwana',(L,)),fr(42,'local','yokkaichi',(L,)),fr(43,'local','kameyama',(L,)),fr(45,'rapid','kameyama'),fr(47,'rapid','nagoya',(N,L)),fr(51,'rapid','mizunami',(N,L)),fr(52,'rapid','nakatsugawa',(N,L)),
   fr(63,'local','setoguchi',(N,L)),fr(66,'section-rapid','nagoya'),fr(67,'section-rapid','kuwana'),fr(68,'section-rapid','yokkaichi'),fr(69,'section-rapid','kameyama',(N,)),fr(70,'rapid','yokkaichi')],
  front=[dict(no=1,service='deadhead',photo=[]),dict(no=3,service='local',photo=['front']),dict(no=5,service='rapid',photo=['front']),dict(no=6,service='section-rapid',photo=['front']),
   dict(no=11,destination='nagoya',photo=['front']),dict(no=12,destination='setoguchi',photo=[]),dict(no=13,destination='tokishi',photo=[]),dict(no=14,destination='kameyama',photo=['front']),dict(no=15,destination='yokkaichi',photo=[]),
   dict(no=17,destination='kozoji',photo=['front']),dict(no=18,destination='tajimi',photo=['front']),dict(no=19,destination='mizunami',photo=[]),dict(no=20,destination='nakatsugawa',photo=[])]),
)
def shift(b,dy): return [round(b[0],4),round(b[1]+dy,4),round(b[2],4),round(b[3]+dy,4)]
lampx=[[0,.34],[.06,.42],[.12,.6],[.2,.8],[.3,.94],[.42,1],[.58,1],[.7,.95],[.8,.85],[.88,.68],[.94,.5],[1,.36]]
side=lambda **k: dict(k)
sy=.031; k1=[('高',.138,.143,.132,.614),('蔵',.294,.150,.133,.620),('寺',.448,.138,.139,.615),('▶',.571,.060,.274,.524),('瀬',.674,.107,.208,.594),('戸',.786,.098,.220,.579),('口',.893,.086,.234,.558)]
k2=[('高',.139,.115,.095,.606),('蔵',.287,.120,.095,.607),('寺',.432,.110,.101,.600),('▶',.525,.042,.238,.497),('瀬',.606,.089,.169,.568),('戸',.718,.082,.177,.555),('口',.829,.071,.193,.531)]
bx=lambda K,dy: [shift([c-w/2,t,c+w/2,b],dy) for _,c,w,t,b in K]
D['types']={
 'roll-narrow':dict(kind='roll',label='細長い幕式',size=[.715,.138],ref='H2 (14枚を正面に補正して実測)',
  edge=dict(color='20,24,20',top=.3,bottom=.1,side=.15,reach=[.06,.16]),lamp=dict(x=lampx,y=[[0,.88],[.12,.95],[.25,1],[.8,1],[1,.95]]),
  layout=dict(split=.402,service={'rapid':[[.102,.266,.203,.722],[.2465,.266,.3765,.722]],'section-rapid':[[.089,.276,.172,.724],[.157,.276,.240,.724],[.226,.276,.305,.724],[.289,.276,.383,.724]],'deadhead':[[.177,.369,.315,.834],[.686,.370,.841,.839]]},slant={'section-rapid':.013},
   destination=dict(y=.415,alone={'2':dict(x=[.2435,.7621],cell=[.1518,.5175]),'3':dict(x=[.1982,.5019,.8017],cell=[.1577,.5304])},withService={'2':dict(x=[.5168,.8302],cell=[.1573,.515]),'3':dict(x=[.494,.6705,.8396],cell=[.1324,.5212])}),
   boxes={'setoguchi':bx(k2,.068)},
   romaji=dict(baseline=.853,capHeight=.139,stretch=.975,alone=.502,withService=.668,at={'setoguchi':.48}))),
 'roll-large':dict(kind='roll',label='大型幕式',size=[.715,.198],ref='H2 (15枚を正面に補正して実測)',
  edge=dict(color='20,24,20',top=.3,bottom=.1,side=.15,reach=[.06,.12]),lamp=dict(x=lampx,y=[[0,.7],[.1,.8],[.28,1],[.72,1],[.93,.86],[1,.78]]),
  layout=dict(split=.384,service={'rapid':[[.0693,.2865,.1768,.7315],[.2205,.2865,.3585,.7315]],'section-rapid':[[.0575,.2865,.146,.7315],[.13,.2865,.2185,.7315],[.2035,.2865,.288,.7315],[.271,.2865,.371,.7315]],'deadhead':[[.1505,.202,.3555,.840],[.630,.179,.872,.874]]},slant={'section-rapid':.014},
   destination=dict(y=.405,alone={'2':dict(x=[.268,.73],cell=[.1776,.5309]),'3':dict(x=[.2084,.5013,.789],cell=[.1861,.5342])},withService={'2':dict(x=[.5333,.8549],cell=[.1785,.533]),'3':dict(x=[.4859,.6743,.8576],cell=[.1653,.4857])}),
   boxes={'setoguchi':bx(k1,.032)},
   romaji=dict(baseline=.873,capHeight=.12,stretch=.99,alone=.5,withService=.679,at={'setoguchi':.503}))),
 'led-3color':dict(kind='led',label='3色LED式',size=[.715,.138],ref='L1 (17表示、33枚を素子ごとに読み取り)',
  matrix=dict(columns=118,rows=16),area=[.971,.682],intervalSeconds=3,
  note='見えている範囲は 118×16 個。素子の間隔 5.885 mm。切替間隔 3 秒は L2。',
  japanese=dict(alone={'2':[26,74],'3':[12,50,88]},withService={'2':[43,86],'3':[44,69,94]},box=[4,1],columns={'setoguchi':[4,24,43,63,68,85,102]}),
  english=dict(row=2,centre=59,withServiceCentre=72,box=[5,2],start={'Nagoya':35,'Kōzōji':38,'Jinryō':38,'Tokishi':31,'Mizunami':29,'Kameyama':29},columns={'Nagoya':[0,8,16,24,33,41]}),
  photo=['deadhead','local/nagoya','local/jinryo','local/kozoji','local/tajimi','local/tokishi','local/mizunami','local/kuwana','local/yokkaichi','local/kameyama','local/setoguchi','rapid/nagoya','rapid/mizunami','rapid/nakatsugawa'],
  palette=dict(red='#ff2a2e',green='#46d84c',orange='#ff7a1e',unlit='#2b2d30',panel='#0e0f11')),
 'front':dict(kind='roll',label='前面幕',size=[.62,.265],ref='S6 (K20 本人), F1 (同じ形の幕の現物)',
  edge=dict(color='112,112,116',top=.6,bottom=.5,side=.6,reach=[.1,.2],ref='S6 (K20 の快速の幕は縁に向かって灰色に沈む)'),
  layout=dict(service={'rapid':[[.139,.236,.412,.766],[.542,.24,.891,.772]],'local':[[.115,.247,.395,.786],[.605,.247,.884,.803]],'section-rapid':[[.066,.224,.271,.784],[.299,.224,.512,.784],[.534,.224,.738,.784],[.770,.224,.955,.784]],'deadhead':[[.115,.247,.395,.786],[.605,.247,.884,.803]]},
   destination=dict(y=.365,alone={'2':dict(x=[.2616,.756],cell=[.277,.541]),'3':dict(x=[.194,.508,.8155],cell=[.29,.541])}),
   romaji=dict(baseline=.918,capHeight=.213,stretch=1,alone=.505)))}
def dump(o,ind=0,key=''):
    pad='  '*ind
    s=json.dumps(o,ensure_ascii=False)
    if not isinstance(o,(dict,list)) or len(s)+len(pad)+len(key)<150: return s
    if isinstance(o,dict): return '{\n'+',\n'.join(f'{pad}  {json.dumps(k,ensure_ascii=False)}: {dump(v,ind+1,k)}' for k,v in o.items())+f'\n{pad}}}'
    return '[\n'+',\n'.join(f'{pad}  {dump(v,ind+1)}' for v in o)+f'\n{pad}]'
open('/home/user/211-5000-Tokai/data/displays.json','w').write(dump(D)+'\n'); json.loads(dump(D))
