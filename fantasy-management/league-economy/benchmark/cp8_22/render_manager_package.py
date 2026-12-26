#!/usr/bin/env python3
"""Render German Commissioner review package from CP8.22 frozen research results. Research only.
Usage: python render_manager_package.py <cp8_22 directory> output/pdf
Requirements reportlab, pypdf, DejaVu Sans fonts. All visualizations are vector data charts.
"""
import json,sys,os,math,gzip
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT,TA_RIGHT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
from reportlab.graphics.shapes import Drawing, Rect, Line, String, PolyLine
from pypdf import PdfWriter
DATA=Path(sys.argv[1]); OUT=Path(sys.argv[2]);OUT.mkdir(parents=True,exist_ok=True)
X=json.load(gzip.open(DATA/"cp8_22_live_top25.json.gz")); S=X["scenarios"]["2027"]; S26=X["scenarios"]["2026"]; S28=X["scenarios"]["2028"]; C=S["cap"]; teams=S["teams"]; T={t["id"]:t for t in teams}; ALL={r["name"]:r for t in teams for r in t["rows"]}; old=428890746; proj=440284255
REF=json.load(open(DATA/"reference_rosters.json")); WK=json.load(gzip.open(DATA/"weekly_result.json.gz")); CUR=json.load(gzip.open(DATA/"curve_results.json.gz"))
for n,f in [('DV','DejaVuSans.ttf'),('DVB','DejaVuSans-Bold.ttf'),('DVS','DejaVuSerif.ttf')]:pdfmetrics.registerFont(TTFont(n,'/usr/share/fonts/truetype/dejavu/'+f))
pdfmetrics.registerFontFamily('DV',normal='DV',bold='DVB',italic='DV',boldItalic='DVB')
NAVY=colors.HexColor('#11283D'); TEAL=colors.HexColor('#087E80'); CYAN=colors.HexColor('#DCEFF0'); SLATE=colors.HexColor('#506579'); GRAY=colors.HexColor('#EDF2F5'); LINE=colors.HexColor('#D5DFE5'); WHITE=colors.white; RED=colors.HexColor('#AC4A38'); GOLD=colors.HexColor('#B4862B')
styles={
 'body':ParagraphStyle('body',fontName='DV',fontSize=9.6,leading=14,textColor=NAVY,spaceAfter=7),
 'lead':ParagraphStyle('lead',fontName='DV',fontSize=12,leading=17,textColor=NAVY,spaceAfter=12),
 'small':ParagraphStyle('small',fontName='DV',fontSize=8,leading=11,textColor=SLATE,spaceAfter=5),
 'table':ParagraphStyle('table',fontName='DV',fontSize=8.1,leading=10.4,textColor=NAVY),
 'tiny':ParagraphStyle('tiny',fontName='DV',fontSize=7.6,leading=9.5,textColor=NAVY),
 'head':ParagraphStyle('head',fontName='DVB',fontSize=8,leading=10,textColor=WHITE),
 'h1':ParagraphStyle('h1',fontName='DVS',fontSize=23,leading=28,textColor=NAVY,spaceAfter=12),
 'h2':ParagraphStyle('h2',fontName='DVB',fontSize=13.2,leading=17,textColor=TEAL,spaceBefore=10,spaceAfter=7),
 'h3':ParagraphStyle('h3',fontName='DVB',fontSize=10.4,leading=13,textColor=NAVY,spaceBefore=7,spaceAfter=4),
 'kicker':ParagraphStyle('kicker',fontName='DVB',fontSize=8.5,leading=11,textColor=TEAL,spaceAfter=5),
 'cover':ParagraphStyle('cover',fontName='DVS',fontSize=35,leading=41,textColor=NAVY,spaceAfter=16),
 'coverlead':ParagraphStyle('coverlead',fontName='DV',fontSize=14,leading=20,textColor=SLATE,spaceAfter=12)}
W,H=A4; LEFT=44; RIGHT=44; WIDTH=W-LEFT-RIGHT
fmt=lambda n:('–' if n is None else f'{n/1e6:,.2f}'.replace(',','X').replace('.',',').replace('X','.'))
pct=lambda n:f'{100*n:.1f}'.replace('.',',')+' %'
short=lambda t:t['team'].replace('Team ','').replace('Ruhr Valley Packers','Packers').replace('Mammoth Marauders','Mammoth')

def p(txt,style='body'):return Paragraph(txt,styles[style])
def pp(v,style='table'):return p(escape(str(v)),style)
def title(s,sub=None):return [p(s,'h1')]+([p(sub,'lead')] if sub else [])
def para(txt):return p(txt)
def h(s):return p(s,'h2')
def small(s):return p(s,'small')
def table(headers,rows,widths=None,tiny=False):
 data=[[pp(a,'head') for a in headers]]+[[pp(a,'tiny' if tiny else 'table') for a in row] for row in rows]
 t=Table(data,colWidths=widths,repeatRows=1,hAlign='LEFT'); t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),NAVY),('ROWBACKGROUNDS',(0,1),(-1,-1),[WHITE,GRAY]),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5),('TOPPADDING',(0,0),(-1,-1),3 if tiny else 6),('BOTTOMPADDING',(0,0),(-1,-1),3 if tiny else 6),('LINEBELOW',(0,0),(-1,0),.7,TEAL),('LINEBELOW',(0,-1),(-1,-1),.6,LINE)]));return t

def box(label,body):
 t=Table([[p(label,'h3')],[p(body)]],colWidths=[WIDTH]);t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),CYAN),('LEFTPADDING',(0,0),(-1,-1),12),('RIGHTPADDING',(0,0),(-1,-1),12),('TOPPADDING',(0,0),(-1,0),8),('BOTTOMPADDING',(0,-1),(-1,-1),7),('LINEBEFORE',(0,0),(0,-1),3,TEAL)]));return t

def kpis(vals):
 cells=[[p(label,'small'),p(val,'h1'),p(desc,'small')] for label,val,desc in vals];t=Table([cells],colWidths=[WIDTH/len(vals)]*len(vals));t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),GRAY),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),10),('RIGHTPADDING',(0,0),(-1,-1),10),('TOPPADDING',(0,0),(-1,-1),9),('BOTTOMPADDING',(0,0),(-1,-1),9),('LINEBEFORE',(1,0),(-1,-1),1,WHITE)]));return t

def bar_chart(items,labels,vals,limit=1.6):
 # two normalized salary usage profiles with a common 100%-line, value labels adjacent.
 d=Drawing(WIDTH,29+34*len(items)); x0=116; barw=WIDTH-x0-52;top=d.height-12
 d.add(Line(x0+barw/limit,15,x0+barw/limit,top,strokeColor=RED,strokeDashArray=[3,3]));d.add(String(x0+barw/limit+4,top-5,'100 %',fontName='DV',fontSize=7,fillColor=RED))
 for i,label in enumerate(items):
  y=top-26-i*34;d.add(String(0,y+11,label,fontName='DVB',fontSize=8,fillColor=NAVY))
  for j,v in enumerate(vals[i]):
   yy=y+(1-j)*13;d.add(Rect(x0,yy,barw*min(v,limit)/limit,10,fillColor=SLATE if j==0 else TEAL,strokeColor=None));d.add(String(x0+barw*min(v,limit)/limit+4,yy+1,pct(v),fontName='DV',fontSize=7,fillColor=NAVY))
 d.add(Rect(0,0,9,9,fillColor=SLATE,strokeColor=None));d.add(String(14,1,labels[0],fontName='DV',fontSize=8,fillColor=NAVY));d.add(Rect(180,0,9,9,fillColor=TEAL,strokeColor=None));d.add(String(194,1,labels[1],fontName='DV',fontSize=8,fillColor=NAVY));return d

def page_story(label,heading,sub=None):return [p(label,'kicker')]+title(heading,sub)
def cover(module,heading,subtitle):return [Spacer(1,21),p('NFL DYNASTY-LIGA  |  COMMISSIONER-REVIEW','kicker'),p(heading,'cover'),p(subtitle,'coverlead'),Spacer(1,10),box('Status: Diskussionsunterlage, kein Ligabeschluss','Robert und Marcel prüfen die Vorschläge gemeinsam. Die Daten sind auf 26. Dezember 2026 eingefroren; alle Reformrechnungen sind kontrafaktische Modelle, keine Prognosen oder realen Cut-Entscheidungen.'),Spacer(1,17),p(module,'h2'),p('Salary-Reform 2027/2028 · Issue #1344 · Draft PR #1576','small'),p('Datengrundlage: Main 45f541f3 · Saison 2026 · Woche 16, gewertet bis Woche 15','small')]
def footer(module):
 def f(c,doc):
  c.setFillColor(NAVY);c.rect(0,H-15,W,15,fill=1,stroke=0);c.setFont('DV',8);c.setFillColor(SLATE);c.drawString(LEFT,H-31,'NFL DYNASTY  /  SALARY-REFORM 2027–2028');c.drawRightString(W-RIGHT,H-31,module);c.setStrokeColor(LINE);c.line(LEFT,41,W-RIGHT,41);c.setFont('DV',8);c.drawString(LEFT,27,'26.12.2026  ·  Entwurf zur gemeinsamen Prüfung');c.drawRightString(W-RIGHT,27,str(doc.page))
 return f
files=[]
def make(name,module,story):
 path=OUT/name; doc=SimpleDocTemplate(str(path),pagesize=A4,leftMargin=LEFT,rightMargin=RIGHT,topMargin=49,bottomMargin=52,title=f'Salary-Reform 2027/2028 – {module}',author='NFL Dynasty-Liga | Commissioner-Review');doc.build(story,onFirstPage=footer(module),onLaterPages=footer(module));files.append(path);return path

def addpage(story,parts):story.append(PageBreak());story.extend(parts)

# Layout: one reading question per page; technical formulas only in E.
styles['guide']=ParagraphStyle('guide',fontName='DV',fontSize=11,leading=16,textColor=NAVY,spaceAfter=9)
def g(t):return p(t,'guide')
def sec(topic,head,lead,parts):return page_story(topic,head,lead)+parts
def sub(t):return h(t)
def note(t):return small(t)
def M(x):return fmt(x)+' Mio.'
def N(x):return f'{x:.2f}'.replace('.',',')
def change(x):return ('+' if x>0 else '')+fmt(x)
def step(story,topic,head,lead,parts):addpage(story,sec(topic,head,lead,parts))
def decision(t):return box('Gemeinsam entscheiden',t)
def curve(r,n=42):return .0025 if r is None else .003+.017*(1-(r-1)/(n-1))**3.5
def rc_chart():
 d=Drawing(WIDTH,190);x=42;y=30;w=WIDTH-66;ht=128
 for i in range(5):
  v=i*.005; yy=y+ht*v/.02;d.add(Line(x,yy,x+w,yy,strokeColor=LINE));d.add(String(0,yy-3,f'{v*100:.1f} %'.replace('.',','),fontName='DV',fontSize=8,fillColor=SLATE))
 for linear,col in [(True,SLATE),(False,TEAL)]:
  pts=[]
  for r in range(1,43):
   v=.003+.017*(1-(r-1)/41) if linear else curve(r)
   pts.extend([x+w*(r-1)/41,y+ht*v/.02])
  d.add(PolyLine(pts,strokeColor=col,strokeWidth=2.2))
 for i in [1,6,12,18,24,30,36,42]:d.add(String(x+w*(i-1)/41-4,15,str(i),fontName='DV',fontSize=8,fillColor=SLATE))
 d.add(String(0,0,'Fantasy-Draftposition',fontName='DV',fontSize=8,fillColor=SLATE));d.add(String(46,174,'Vorschlag: Potenzkurve',fontName='DVB',fontSize=9,fillColor=TEAL));d.add(String(270,174,'Lineare Vergleichskurve',fontName='DV',fontSize=9,fillColor=SLATE))
 return d
def corechart():
 d=Drawing(WIDTH,178); x=80; w=WIDTH-x-55; ref=REF['scenarios'][str(C)]
 for i,r in enumerate(ref):
  y=141-i*38
  d.add(String(0,y+6,str(r['n'])+' Spieler',fontName='DVB',fontSize=10,fillColor=NAVY))
  start=x
  for val,col in [(r['coreBudget'],TEAL),(r['rookieBudget'],GOLD),(REF['kicker']+r['reserveBudget'],SLATE)]:
   wd=w*val/C;d.add(Rect(start,y,wd,23,fillColor=col,strokeColor=None));start+=wd
  d.add(String(x+5,y+7,fmt(r['coreBudget']),fontName='DVB',fontSize=9,fillColor=WHITE))
 for i,(lab,col) in enumerate([('17 Leistungsträger',TEAL),('Rookies',GOLD),('Kicker + Tiefe',SLATE)]):
  xx=[0,196,328][i];d.add(Rect(xx,0,9,9,fillColor=col,strokeColor=None));d.add(String(xx+14,1,lab,fontName='DV',fontSize=8,fillColor=NAVY))
 return d
def prices(names):
 return [[n,next(short(t) for t in teams if ALL[n] in t['rows']),fmt(ALL[n]['projected']),fmt(ALL[n]['performance']),fmt(ALL[n]['price'])] for n in names]
snapshot='Kaderstand 26.12.2026, NFL-Leistungsdaten bis abgeschlossene Woche 15. 2027 ist eine eingefrorene Modellrechnung, keine NFL-Prognose; keine tatsächlichen Cuts oder rückwirkenden Schulden. Preise in Mio.'
transition='Für die Rechnung erhalten die Jahrgänge 2025/26 Schattenverträge nach 42er-Kurve und historischen Vorjahres-Caps; dokumentierte Cuts beenden den Fixpreis. Diese Behandlung ist keine beschlossene Übergangsregel.'
north=[['Chancengleichheit','Aufholen ermöglichen, nicht gleiche Ergebnisse erzwingen.'],['Gutes Management','Draft, Trades, Entwicklung und Planung sollen sich lohnen.'],['Keine zementierten Vorteile','Erfolg bleibt angreifbar; wiederholt gut zu managen lohnt sich.'],['Wirtschaftliche Folgen','Wertvolle Spieler binden Budget und erzeugen echte Abwägungen.'],['Strategische Freiheit','Win-now, Reload, Rebuild und Nachwuchs bleiben mögliche Wege.'],['Umsetzbarkeit','Regeln verständlich, transparent und zuverlässig durchsetzbar.']]
# Hauptpapier
m=[p('NFL DYNASTY-LIGA  |  DISKUSSION 2027/28','kicker'),p('Erfolg immer wieder<br/>neu verdienen','cover'),p('Die Salary-Reform in drei Schritten','coverlead'),g('Unsere Liga soll gutes Management belohnen, ohne langfristige Vorherrschaft zu garantieren. Wir wollen das bestehende Spiel nicht neu erfinden: Drafts, Trades, erfolgreiche Entwicklung und unterschiedliche Wege zur Championship sind Stärken, die wir erhalten wollen.'),g('Die Frage ist, ob der heutige Cap noch die richtigen wirtschaftlichen Entscheidungen erzeugt: Nur die 20 teuersten Spieler zählen. Weitere Spieler können wirtschaftlich kostenlos gehalten werden. Rookie-Gehälter beginnen bei null und steigen mit der Leistung. Die positionsübergreifende Bewertung bildet nicht immer ab, wie schwierig ein Spieler in unserer Aufstellung zu ersetzen ist.'),sub('Woran wollen wir die Reform messen?'),table(['Sechs Ziele unseres Nordsterns','Bedeutung'],north,[175,332]),note('Nordstern v1.0, 14.11.2026: Robert bestätigt alle sechs; Marcel die ursprünglichen fünf. Ziel 6 und ligaweite Ratifizierung sind noch zu dokumentieren.'),box('Keine beschlossene Reform','Robert und Marcel prüfen das Paket, anschließend diskutieren alle sechs Manager Modell und Zeitpunkt getrennt.')]
step(m,'HAUPTPAPIER · 1','Was ein Spieler kostet','Leistung, Positionswert und Rookie-Vertrag.',[
 g('Ein Quarterback kann viele Punkte erzielen und trotzdem leichter ersetzbar sein als ein Elite-Tight-End. Wir starten bei der Leistung der vergangenen drei Jahre und bewerten zusätzlich, wie wichtig der Spieler für eine Position in unserem Ligaformat ist. Damit wird nicht jeder QB günstiger: ein besonders wertvoller QB kann sogar teurer werden.'),
 table(['Spieler (2027 Modell)','Bisher','Neue Leistung'],[[n,fmt(ALL[n]['projected']),fmt(ALL[n]['performance'])] for n in ['Justin Herbert','Sam Darnold','Trey McBride','Brock Bowers','Josh Allen']],[235,136,136]),
 note('Gesamteffekt aus neuer Leistungskurve und Positionskritikalität; kein isolierter Kritikalitätseffekt.'),
 g('Für Rookies schlagen wir feste, vorher bekannte Gehälter über drei bis fünf Jahre vor. Der frühe Pick kostet mehr, ein später Steal bleibt mehrere Jahre günstig. Wer einen Rookie tradet, gibt den Vertrag mit. Ein Cut beendet ihn endgültig. Das Maximum für den Startpreis beträgt 2 % des Vorjahres-Caps.'),
 decision('Wollen wir die neue Leistungsbewertung und Rookie-Verträge? Die wirtschaftliche Bewertung eines Spielers und sein tatsächlicher Vertrag werden dabei getrennt.')])
step(m,'HAUPTPAPIER · 2','Mehr Kaderfreiheit, ein Budget','50 reguläre Plätze plus 5 IR – jeder gehaltene Spieler kostet Salary.',[
 g('Mehr Platz ermöglicht Entwicklung und Verletzungsabsicherung. Aber wenn alles hinter den 20 teuersten Spielern gratis bleibt, kann ein Team zusätzliche Spieler ohne wirtschaftliche Entscheidung sammeln. Deshalb rechnen wir künftig den ganzen Kader an. Der Cap basiert auf Leistung: Summe der 150 höchsten Performance-Gehälter im Markt, geteilt durch unsere sechs Teams. Kein Rookie-Vertrag beeinflusst diesen Index.'),
 kpis([('HEUTE 2026',fmt(old),'Mio. · Top-20-Anrechnung'),('NEU 2026',fmt(S26['cap']),'Mio. · voller Kader'),('NEU 2027',fmt(C),'Mio. · Schattenrechnung')]),
 g('Das Ziel sind nicht höchstens 25 Spieler, sondern ein Budget in der Größenordnung von 25 Top-Spielern. Ein 30er-Kader kann mehr Geld in Stars stecken; ein 40er oder 45er-Kader investiert mehr in Tiefe und Entwicklung. Sieben Draft-Runden schaffen erst mit diesem zusätzlichen Raum und den planbaren Rookie-Preisen mehr Chancen.'),
 corechart(),Spacer(1,8),note('Gleiches Budget von 540,80 Mio.; Balken zeigen die Aufteilung eines Modellkaders. Zahlen im grünen Segment: Budget für 17 Leistungsträger.'),
 decision('Wollen wir mehr Kaderplätze, volle Anrechnung und diesen gemeinsamen Cap? Ist die Balance zwischen Starqualität, Tiefe und Reserve richtig?')])
step(m,'HAUPTPAPIER · 3','Wirtschaften über das ganze Jahr','Cap Space ist eine strategische Ressource, nicht nur eine Deadline-Zahl.',[
 g('Wir erlauben bewusste Überziehungen für einen Championship Run, buchen aber neu verursachte Zusatzüberzüge als Schuld. Ein freiwilliger Cut gibt nicht das gesamte Gehalt frei; die Gebühr sinkt mit der Zeit im Team. Wer an der Deadline nicht regelkonform ist, verliert automatisch Spieler, zunächst jeweils den sechstteuersten. Zwangs-Cuts erzeugen keine zusätzliche Gebühr.'),
 g('Die App zeigt Gehälter, Rookie-Verträge, Cap Space, Nettoentlastung und die hypothetische Cut-Liste jederzeit. Niemand muss Formeln oder eine eigene Buchhaltung führen. Die gewünschte Änderung ist: Salary bei Entscheidungen das ganze Jahr berücksichtigen.'),
 table(['Alternative','Vorteil','Nachteil'],[['Status quo','Vertraut, weniger Reibung','Tiefe außerhalb Top 20 ohne Cap-Preis.'],['Kadererhöhung allein','Mehr Entwicklung, leicht umsetzbar','Kostenlose Konzentration kann steigen.'],['Vollmodell Top 25 / 2 %','Flexibles Budget, erkennbare Kosten, Planung','Mehr Druck, aufwendiger App-Vollzug; Langzeitwirkung noch offen.']],[120,186,201]),
 sub('Einführung getrennt entscheiden'),g('Das neue Modell macht 2027 als vollständige Einführung denkbar, sofern die gemeinsame Prüfung, der Übergang und die App rechtzeitig funktionieren. Eine gestufte Einführung – 2027 mehr Kaderplätze unter aktuellem Salary, 2028 komplette Reform – bleibt ernsthaft möglich. Kein Automatismus.'),
 decision('Welche Regeln und welches Timing möchten wir? Anlage A erklärt den Zusammenhang; B zeigt alle sechs Kader; C die Strategien; D die Forschung; E die exakte Technik.')])
make('01_Hauptpapier_Salary-Reform.pdf','Hauptpapier',m)
# Anlage A
a=[p('ANLAGE A  |  REGELENTWURF','kicker'),p('Vom Spielergehalt<br/>zur Kaderstrategie','cover'),p('Eine verständliche Herleitung, keine Formelsammlung','coverlead'),g('Die Reform folgt drei Fragen: Was ist ein Spieler wert? Wie viel Budget hat ein Team für seine gewünschte Kaderstruktur? Und wie sorgen wir dafür, dass Budgetentscheidungen nicht erst an der Cap Deadline relevant werden?'),box('So ist der Entwurf zu lesen','Heute geltende Regeln sind vom bevorzugten Reformvorschlag getrennt. Die neuen Regeln sind Roberts Forschungspräferenz, nicht von der Liga beschlossen. Die exakten Formeln stehen ausschließlich in Anlage E.'),sub('I · Was kostet ein Spieler?'),g('1. Leistung und Positionskritikalität<br/>2. Rookie-Verträge: Preis, Entwicklung und Bindung'),sub('II · Wie stellen wir einen Kader zusammen?'),g('3. Mehr Kaderplätze, aber keine kostenlose Tiefe<br/>4. Gemeinsamer Performance-Cap: Top 25 als Budgetanker<br/>5. Sieben Rookie-Draftrunden als Folge'),sub('III · Wie wirtschaften wir über das Jahr?'),g('6. Cap-Überziehung und Schulden<br/>7. Freiwillige Cuts und Trades<br/>8. Deadline, Zwangs-Cuts und permanenter Ausblick<br/>9. Entscheidung, Einführung und App'),note(snapshot)]
step(a,'I · 1 / LEISTUNG','Warum neue Spielergehälter?','Wir wollen echte Leistung bezahlen, aber im Kontext unserer Aufstellung.',[
 g('Heute orientiert sich das jährliche Salary an historischen Fantasy-Punkten. Das ist nachvollziehbar und unabhängig von Einschätzungen der Manager. Aber Punkte haben je nach Position unterschiedliche Bedeutung. In unserer Liga starten wir zwei QB, zwei RB, zwei WR, zwei TE, vier FLEX und einen Kicker.'),
 g('Quarterbacks erzielen im Allgemeinen viele Fantasy-Punkte. Hinter den Top-QBs gibt es aber weitere einsetzbare Optionen. Bei zwei verpflichtenden TE-Plätzen pro Team sind zwölf Tight Ends schon allein für die festen Slots gefragt. Ein McBride oder Bowers kann über einen durchschnittlichen Ersatz einen erheblichen Vorteil schaffen, obwohl seine absoluten Punkte geringer sind als die eines QB.'),
 sub('Vorschlag: Leistung + Kritikalität'),g('Jährlich ermitteln wir die Leistung aus den letzten drei Saisons, wobei sowohl Punkte pro gespieltem Spiel als auch Verfügbarkeit zählen. Anschließend wird die positionsspezifische Ersetzbarkeit berücksichtigt. Spitzenleistung bleibt teuer; positionsübergreifend verändert sich die Verteilung.'),
 table(['Position','Bisheriger Gehaltsanteil Top 150','Neu: Performance Top 150'],[['QB','31,3 %','27,6 %'],['RB','26,2 %','27,8 %'],['WR','32,2 %','33,2 %'],['TE','6,9 %','8,0 %'],['K','3,4 %','3,4 %']],[87,210,210]),
 note('2027-Schattendaten; jeweils eigene Top-150-Marktgruppe. Veränderungen sind gemeinsamer Effekt von Leistungskurve und Kritikalität. Rundungsdifferenzen möglich.'),
 decision('Soll die Salary-Bewertung besser an die Bedeutung eines Spielers in unserem Ligaformat angepasst werden?')])
step(a,'I · 1 / LEISTUNG','Wie sich das in echt auswirkt','Ein neuer Preis ist keine Aussage darüber, wie wir einen Spieler nächstes Jahr einschätzen.',[
 table(['Spieler','Team','Heute projected 2027','Leistung neu 2027','Tatsächlich neu'],prices(['Justin Herbert','Sam Darnold','Trey McBride','Brock Bowers','Josh Allen']),[145,102,90,87,83]),
 g('Herbert und Darnold wären in dieser Preiswelt günstiger. McBride wird teurer. Bowers steigt ebenfalls; in dieser Rechnung entspricht sein tatsächlicher Preis dem Leistungswert. Allen wird trotz der veränderten QB-Gewichtung teurer – Elite-QBs bleiben wertvoll.'),
 sub('Zwei unterschiedliche Werte'),g('<b>Performance Salary:</b> Was wäre der Spieler nach dem Leistungsmodell wert? Diesen Betrag berechnet die App für jeden Spieler, auch wenn gerade ein Rookie-Festvertrag gilt. <b>Tatsächliches Salary:</b> Was zahlen wir heute tatsächlich? Bei einem erfahrenen Spieler entspricht es grundsätzlich dem leistungsbasierten Preis inklusive Mindestregel, bei einem Rookie kann sein Vertrag den Betrag bestimmen.'),
 g('Diese Trennung ist wichtig: Die Leistung des gesamten Spielermarktes definiert später das Budget. Rookie-Verträge definieren, wie viel ein individueller Manager tatsächlich ausgibt. Ein guter Draft spart somit Budget, ohne den gemeinsamen Cap nach unten zu ziehen.'),
 box('Was wir in Kauf nehmen','Verletzungen, historische Rollen und Positionsranking beeinflussen den Jahrespreis. Die Berechnung ist kein Ranking zukünftiger NFL-Leistung. Es kann einzelne Preisänderungen geben, die subjektiv überraschend sind.'),note(snapshot)])
step(a,'I · 2 / ROOKIES','Warum feste Rookie-Verträge?','Ein Draft soll nicht nur sportlichen, sondern auch wirtschaftlichen Wert schaffen.',[
 g('Heute startet ein neuer Rookie mit 0 Salary. Danach steigt sein Preis nach der Leistung. Das hilft beim Einstieg, macht den wirtschaftlichen Vorteil einer guten Draftentscheidung aber wenig planbar. Ein früh gedrafteter und ein spät gedrafteter Spieler haben im ersten Jahr beide null Kosten.'),
 g('In der NFL ist der Rookie-Preis abhängig von der Draftposition und über eine feste Zeit vereinbart. Wir übernehmen die Idee, nicht die NFL-Gehälter eins zu eins. Bei uns bleibt das Startgehalt zwischen früh und spät abgestuft: 65 % Fantasy-Draftposition, 35 % NFL-Draftposition. Beide beziehen sich auf das Vorjahresbudget. Der höchste mögliche Startbetrag beträgt glatt 2 %.'),
 rc_chart(),
 note('Vorschlag: 42 nominale Picks, 2,0 % bis 0,3 %, NFL-undrafted-Komponente 0,25 %. Die lineare Vergleichsform ist bei mittleren/späten Picks teurer; keine zusätzliche Variante beschlossen.'),
 g('Der Vertrag ist sofort bekannt und kann unabhängig von zukünftiger Leistung geplant werden. Ein später Pick ist jetzt nicht mehr kostenlos, aber grundsätzlich günstiger. Wer früh richtig liegt, bekommt einen sportlichen Vorteil; wer spät richtig liegt, kann über mehrere Jahre einen besonders großen wirtschaftlichen Vorteil bekommen.'),
 decision('Wollen wir diese planbaren Vertragsvorteile? Ist 2 % als Maximum ein plausibler Preis für den besten möglichen Rookie-Pick?')])
step(a,'I · 2 / ROOKIES','Steals, Risiken und Laufzeiten','Gute Draftentscheidungen sollen mehrjährige wirtschaftliche Folgen haben.',[
 table(['Fantasy-Runde','1','2','3','4','5','6','7'],[['Vertragsjahre','3','3','3','4','4','5','5']],[157,50,50,50,50,50,50,50]),
 table(['Jahr im Vertrag','1','2','3','4','5'],[['Anteil am Startpreis','100 %','125 %','150 %','175 %','200 %'],['Beispiel 4 Mio.','4','5','6','7','8']],[157,70,70,70,70,70]),
 g('Jede Stufe bezieht sich auf den ursprünglichen Startpreis, nicht auf den Vorjahresvertrag. Ein später Pick kann länger zu einem günstigen Preis gehalten werden. Die Kehrseite: Auch ein Rookie, der sich nicht wie erwartet entwickelt, kostet Salary.'),
 table(['Beispiel 2027','Leistungswert','Vertragspreis','Differenz (Leistung − Preis)'],[[n,fmt(ALL[n]['performance']),fmt(ALL[n]['price']),change(ALL[n]['performance']-ALL[n]['price'])] for n in ['Ashton Jeanty','Jaxson Dart','Jeremiyah Love']],[179,100,100,128]),
 g('Jeanty und Dart illustrieren mögliche Vertragsvorteile. Love illustriert das Risiko: Im Modell kostet der Vertrag 10,13 Mio. bei 3,17 Mio. Leistungswert. Das ist keine Bewertung seiner künftigen Entwicklung. Sein Startgehalt sinkt gegenüber der älteren 3,5-%-Variante von 14,11 auf 8,10 Mio.'),
 box('Warum nicht 3,5 %?','Rookies waren bisher im ersten Jahr kostenlos. Das frühere NFL-inspirierte Maximum erwies sich für unsere Fantasy-Kader als zu belastend. Zwei Prozent schonen gerade die frühen Entwicklungsinvestitionen.'),
 note(transition)])
step(a,'I · 2 / ROOKIES','Verträge bei Trade, Cut und Free Agency','Ein guter Vertrag ist ein Asset. Er wird nicht bei jedem Teamwechsel neu erfunden.',[
 g('<b>Trade:</b> Der ursprüngliche Vertrag wechselt mit dem Spieler. Seine Restlaufzeit und die bekannten Preisstufen bleiben bestehen. Damit kann ein günstiger Rookie auch als Trade-Asset wertvoll sein.'),
 g('<b>Cut:</b> Der Festvertrag endet unwiderruflich. Wird der Spieler erneut verpflichtet, gilt sofort sein Performance-Preis, mindestens aber seine noch gültige ursprüngliche Vertragsstufe. Ist die ursprüngliche Dauer abgelaufen, entfällt dieses Rookie-Minimum. So kann man den Vertrag nicht durch Cut und erneuten Add zurücksetzen.'),
 g('<b>Fantasy-undrafted:</b> Wer in unserem Rookie-Draft nicht ausgewählt wurde, hat keinen Festvertrag. Er startet leistungsbasiert mit einem NFL-draftabhängigen Mindestgehalt. Nach der modellierten ursprünglichen Dreijahresphase entfällt dieses Minimum. Die allgemeine Alters-Mindestregel bleibt bestehen.'),
 table(['Beidseitig undrafted, ohne Leistung','Jahr 1','Jahr 2','Jahr 3','Etablierter J4'],[['Mindestpreis am stabilen Anker 428,89 Mio.','1,07','1,34','1,61','1,72']],[215,73,73,73,73]),
 g('Ziel: Ein ungedrafteter Rookie ohne Leistung soll günstiger sein als ein etablierter Free Agent ohne Leistung. Das gilt bei konstantem Cap-Anker. Bei stark sinkendem Cap muss die exakte Mindestpreis-Relation noch abgesichert werden. Ein guter undrafted Spieler darf selbstverständlich mit seiner Leistung teurer werden.'),
 decision('Sollen gute Rookie-Verträge übertragbar und Cuts endgültig sein? Übergang, Laufzeit des Undrafted-Floors und Schutz bei sinkendem Cap sind vor Inkraftsetzung exakt zu klären.')])
step(a,'II · 3 / KADER','Mehr Plätze für echte Entwicklung','Kaderplätze sind Spielraum – und keine Pflicht, jeden Platz zu füllen.',[
 g('Heute haben wir 30 reguläre Plätze, fünf IR und zwei Taxi-Plätze. Begrenzter Raum führt dazu, dass wir Entwicklungsprojekte früh aufgeben oder während der Saison öfter Ersatz suchen müssen. Mehr reguläre Plätze erleichtern, über mehrere Rookie-Jahrgänge zu planen, Verletzungen abzufangen und einen Spieler länger zu beobachten.'),
 g('Wir schlagen daher maximal 50 reguläre Plätze plus fünf IR vor, ohne Taxi Squad. Der IR-Platz schafft Platz für einen berechtigten verletzten Spieler, aber keinen Salary-Rabatt.'),
 sub('Warum nicht einfach nur mehr Plätze?'),g('Heute zählen nur die 20 teuersten Gehälter. Ein Spieler auf Platz 21 mit 5 Mio. Salary verursacht keine zusätzliche Cap-Belastung, solange er nicht in die Top 20 kommt. Bei 50 Plätzen wäre dieser Effekt noch größer. Der neue Cap soll dagegen jede Entscheidung abbilden.'),
 table(['Beispiel: zusätzlicher Reservespieler','Heute Top 20','Neu voller Kader'],[['Spielergehalt','5 Mio.','5 Mio.'],['Zusätzliche Cap-Nutzung','0 Mio.','5 Mio.'],['Platz im Kader','1','1']],[235,136,136]),
 g('Beispiel Mighty Giants: Cam Skattebo steht bei heutigem Salary von 7,96 Mio. auf Rang 21 und zählt daher mit 0 Mio. In der 2027-Schattenrechnung bindet er 9,51 Mio. vollständig. Die Preisänderung und die neue Anrechnung wirken hier zusammen.'),
 decision('Wollen wir mehr Raum, aber jeden gehaltenen Spieler inklusive IR bezahlen? Die Kadergröße ist eine Wahl, kein vorgeschriebener Zielwert.')])
step(a,'II · 4 / CAP','Wie viel Geld braucht ein Team?','Ein Budget, das sich am Leistungsniveau der Liga orientiert.',[
 g('Der ursprüngliche Gedanke war, die Top 120 Spieler fair auf sechs Teams verteilen zu können, ohne dass jedes Team tatsächlich nur 20 Spieler hält. Bei voller Anrechnung und kostenpflichtigen Rookies brauchen auch Reserven, Nachwuchs, Verletzungsersatz und Schulden Platz im Budget.'),
 g('Deshalb nehmen wir die besten 150 reinen Performance-Gehälter des gesamten Marktes, addieren sie und teilen durch sechs. Das entspricht dem Durchschnittsbudget für 25 Top-Spieler pro Team. Der Faktor beträgt 1,0. Rookies gehen mit ihrer Performance in den Index ein, nicht mit ihrem jeweiligen Festvertrag. Allgemeine Mindestaufschläge sind ebenfalls kein Bestandteil des Index.'),
 kpis([('S0 2027',fmt(proj),'Mio. · Top 20'),('NEU TOP 20',fmt(S['cap20']),'Mio. · reine Performance'),('NEU TOP 25',fmt(C),'Mio. · reine Performance')]),
 g('Ein Manager kann 25 sehr teure Spieler wählen und wenig Slack behalten. Ein anderer baut mit weniger teuren Spielern einen tiefen Kader. Es gibt keine Top-25-Besitzgrenze und keinen separaten Rookie-Cap. Die 25 sind ein gemeinsamer Budgetanker, keine Pflichtaufteilung.'),
 box('Warum nicht einfach Faktor 0,9?','Die bisherigen 0,9-Tests und 3,5-%-Rookie-Preise erzeugten bei voller Anrechnung sehr viel unmittelbaren Anpassungsdruck. Die neue Hauptvariante hält den Leistungsindex nachvollziehbar und schafft Raum für mehr als nur die Spitzenspieler.'),
 decision('Sind 25 Top-Spieler als Budgetanker richtig, oder wollen wir gemeinsam enger bzw. großzügiger budgetieren?')])
step(a,'II · 4 / CAP','Was kostet mehr Tiefe?','Gleicher Cap von 540,80 Mio. – vier unterschiedliche Kaderstrategien.',[
 g('Unser Modellkader hat 12 Nicht-Kicker-Starter, fünf hochwertige Backups und einen Kicker. Dazu kommen Rookies aus mehreren Jahrgängen und weitere Reserven. Alle vier Varianten haben dasselbe Budget.'),
 corechart(),Spacer(1,10),table(['Spieler','R1','R2–3','R4+ / UD','Weitere Tiefe','Budget 17 Kern vs 35'],[[r['n'],len(r['high']),len(r['solid']),len(r['late']),r['reserve'],change(r['coreBudget']-REF['scenarios'][str(C)][1]['coreBudget'])] for r in REF['scenarios'][str(C)]],[64,55,72,83,92,141]),
 g('Ein 30er-Kader kann statt des ausgewogenen 35ers rund 31,46 Mio. mehr in die 17 Leistungsträger stecken. 40 Spieler verlangen einen um 28,73 Mio., 45 einen um 62,75 Mio. günstigeren Kern. Das ist der beabsichtigte Trade-off. Günstig entwickelte Starter können die Rechnung verbessern.'),
 g('Ein sehr enger 25er-Kader kann sportlich stark sein. Im Wochen-Replay 2026 hatten 53 % der 25er-Portfolios mit einem Kicker mindestens eine Nicht-Kicker-Starterlücke; bei 35ern mit 20 Elite-Spielern waren es 42,4 %. Durchschnittlicher Cap Space: 2,58 statt 23,95 Mio. Keine eindeutige Winning-Strategie.'),
 note('Modellkader und unabhängige 2026-Portfolios, keine Titelprognose. Details und methodische Grenzen in C/D.')])
step(a,'II · 5 / DRAFT','Warum sieben Runden jetzt Sinn machen','Der zusätzliche Raum und die bekannten Rookie-Preise ermöglichen mehr Entwicklungspfade.',[
 g('Heute draften wir fünf Runden, also bis zu 30 Rookies. Wenn wir mehr reguläre Kaderplätze bereitstellen, können wir zwei weitere Runden nutzen: sieben Runden mit bis zu 42 nominalen Picks. Die beiden späten Runden eröffnen zusätzliche Chancen auf günstige Entwicklungsprojekte, ohne dass diese Spieler dadurch kostenlos werden.'),
 g('Die Draftposition bestimmt den Preis und die Laufzeit. Runde 6 und 7 bieten jeweils fünf Vertragsjahre. Ein Manager, der besonders wenig Cap Space hat oder bereits viele Entwicklungsprojekte hält, kann einen Pick wie in Sleeper vorgesehen auslassen. Es braucht keinen besonderen Zwang zum Picken.'),
 table(['Pick','Fantasy-Kurvenanteil','Möglicher Startpreis Mio.','Laufzeit'],[[i,N(100*curve(i))+' %',fmt(old*(.65*curve(i)+.35*.0025))+' – '+fmt(old*(.65*curve(i)+.35*.02)),[3,3,3,4,4,5,5][(i-1)//6]] for i in [1,7,13,19,25,31,37,42]],[79,140,183,105]),
 note('Illustrativer Vorjahres-Cap 428,89 Mio.; Spanne je nach NFL-Draftposition. Alle tatsächlichen Preise werden vor dem Draft angezeigt. Nominale Position bleibt bei ausgelassenem Pick bestehen.'),
 g('Die Kehrseite: Mehr Picks können mehr Bindung und weniger sofortige Free Agents bedeuten. Ob die Liga 6/7 wirklich braucht, ist daher ein sachlicher Diskussionspunkt.'),
 decision('Wollen wir die neuen Entwicklungsmöglichkeiten über sieben Runden nutzen?')])
step(a,'III · 6 / ÜBERZIEHUNG','Was passiert, wenn ich zu viel ausgebe?','Ein Championship Run bleibt möglich – mit bewusst eingegangenen Konsequenzen.',[
 g('Heute ist die Cap Deadline der zentrale Kontrollzeitpunkt. Wir möchten, dass die wirtschaftlichen Konsequenzen schon während des Jahres sichtbar sind. Es geht nicht um ein ständiges hartes Add-Verbot: Wir dürfen mehr ausgeben, buchen aber den zusätzlich verursachten Überzug als Schuld.'),
 g('Bei einem vereinfachten Cap von 100 beginnt ein Team mit 90 Belastung. Nach einer Verpflichtung liegt es bei 120: 20 neue Schuld. Wenn es auf 105 zurückgeht und später auf 115 steigt, entstehen erneut 10 Schuld. Auch wenn der alte Höchststand 120 nicht erreicht wird.'),
 table(['Belastung vorher','Nachher','Neue Schuld','Gebucht gesamt'],[[90,120,20,20],[120,105,0,20],[105,115,10,30],[115,115,0,30],[115,90,0,30],[90,110,10,40]],[127,127,126,127]),
 g('Unveränderte Belastung verursacht keine neue Schuld. Eine Entlastung reduziert das laufende Salary, erstattet aber keine bereits gebuchte Schuld. Die Schuld selbst erzeugt keine weitere Schuld. Der Manager sieht die Buchung und den aktualisierten Deadline-Outlook nach jeder Transaktion.'),
 box('Reales Budgetbeispiel','Mighty Giants hätten 2026 neu 9,95 Mio. Space. Ein zusätzliches Salary von 12 Mio. würde bei ansonsten unverändertem Kader rund 2,05 Mio. neue Schuld erzeugen. Das ist nur eine What-if-Rechnung.'),
 decision('Wollen wir bewusstes Überziehen erlauben und den neu verursachten Betrag später vollständig berücksichtigen?')])
step(a,'III · 7 / CUTS UND TRADES','Ein Cut ist keine kostenlose Rückgabe','Wer Spieler aufnimmt, entscheidet sich bewusst – aber kann später weiterhin handeln.',[
 g('Beim freiwilligen Cut wird eine Gebühr als Dead Cap bis zur Deadline gebucht. Je länger ein Spieler im eigenen Team gehalten wurde, desto kleiner ist die Gebühr. Entscheidend sind überstandene Cap Deadlines im aktuellen Team, nicht NFL-Erfahrungsjahre.'),
 table(['Überstandene Deadlines','0','1','2','3+'],[['Gebühr vom Salary','50 %','30 %','15 %','5 %'],['20 Mio. Salary: Dead Cap','10','6','3','1'],['Nettoentlastung','10','14','17','19']],[227,70,70,70,70]),
 g('Ein Spieler mit 20 Mio. Salary und keiner überstandenen Deadline setzt bei einem freiwilligen Cut nur 10 Mio. Netto-Budget frei. Ein Trade kann das ganze Salary übertragen, sofern kein Gegenspieler im Gegenzug kommt. Beim neuen Besitzer startet die Haltedauer erneut; bereits gebuchte Schulden bleiben beim alten Team.'),
 g('Warum? Ein Manager soll nicht ohne wirtschaftliche Folgen ständig Spieler aufnehmen und fallen lassen. Gute langfristige Entscheidungen und vorausschauende Trades gewinnen an Wert. Aber die Regel kann das Korrigieren einer Fehlentscheidung erschweren.'),
 box('Der Unterschied zum Zwangs-Cut','Ein mechanischer Auto-Cut an der Deadline ist keine freiwillige Transaktion und erzeugt keine zusätzliche Gebühr. Sonst könnten sich Gebühren und erzwungene Cuts gegenseitig verstärken. Der Verlust eines Spielers ist bereits eine Konsequenz.'),
 decision('Sind die gestaffelten Gebühren ein guter Kompromiss zwischen Bindung und Flexibilität?')])
step(a,'III · 8 / DEADLINE','Was passiert an der Cap Deadline?','Der Outlook zeigt die Konsequenz bereits vorher – nicht erst am Stichtag.',[
 g('An der Deadline zählt der ganze Kader inklusive IR, zusätzlich das gebuchte Cut-Dead-Cap und die vollständige Überzugsschuld. Liegt die Gesamtbelastung über dem Cap, wird zunächst jeweils der sechstteuerste Spieler entfernt, bis das Team regelkonform ist. Die fünf teuersten sind nur zunächst geschützt. Reicht das nicht, können im Extremfall auch sie verloren gehen.'),
 sub('Beispiel: Mighty Giants, 2027-Schattenrechnung'),
 table(['Schritt','Belastung Mio.','Cap Space Mio.'],[['Vor Deadline',fmt(T[1]['payroll']),fmt(T[1]['space'])]]+[[c['name']+' − '+fmt(c['salary']),fmt(c['remainingBurden']),fmt(C-c['remainingBurden'])] for c in T[1]['outlook']['cuts']],[250,128,129]),
 g('In dieser eingefrorenen Rechnung wären Barkley und Walker betroffen. Das ist keine Empfehlung und keine tatsächliche Cut-Entscheidung. Nach Abwicklung werden bereits gebuchte Schulden zurückgesetzt. Wird ein Spieler durch einen Auto-Cut frei, kann er im gemeinsamen Free-Agent-Markt landen, sodass nicht nur sein bisheriger Besitzer eine Option auf ihn hat.'),
 g('DennisLACards hätte in derselben Preiswelt 152,82 Mio. freien Raum und keinen hypothetischen Auto-Cut. Der Raum eröffnet Beschaffungsoptionen; er ist keine Garantie auf konkrete Spieler oder Titel. Alle Manager können um freigesetzte Spieler konkurrieren.'),
 decision('Wollen wir diese konsequente Deadline mit gebührenfreien mechanischen Cuts und ständig sichtbarer hypothetischer Liste?')])
step(a,'III · 9 / APP UND ENTSCHEIDUNG','Was muss ich als Manager tun?','Die App berechnet – wir entscheiden.',[
 g('Die wirtschaftliche Berechnung ist komplexer als heute. Für Manager soll sie einfacher nutzbar werden: Wir brauchen keine Tabellenkalkulation und müssen keine Formel verstehen. Wir müssen nur erkennen, ob eine Verpflichtung in unser Budget passt und wie viel Flexibilität danach bleibt.'),
 table(['Anzeige in der App','Nutzen'],[['Performance Salary / tatsächliches Salary','Leistung von Vertragspreis unterscheiden.'],['Rookie-Draft-Gehalt / Restlaufzeit','Pick, Trade und Entwicklung planen.'],['Cap Space / gebuchte Schulden','Finanziellen Spielraum vor und nach Move erkennen.'],['Nettoentlastung bei Cut / Trades','Die wirtschaftliche Folge vorab verstehen.'],['Permanenter Deadline-Outlook','Betroffene Spieler, Entlastung und Restüberhang jederzeit sichtbar.']],[209,298]),
 g('Die Reform muss zusammenhängend funktionieren, wir können sie aber in Entscheidungsmodule zerlegen: Leistungsbewertung, Rookie-Verträge, Kader/Cap/Draft und ganzjährige Verantwortung. Werden Teile verändert, prüfen wir auch die Schnittstellen, insbesondere Rookie-Budget und volle Anrechnung.'),
 sub('Erst Modell, dann Einführung'),g('2027 ist denkbar, sofern Marcel und alle Manager gemeinsam entscheiden, die Übergangsverträge sauber geklärt werden und App/Sleeper zuverlässig vorbereitet sind. Alternativ zunächst 2027 Kadererweiterung bei heutigem Salary, Vollreform 2028. Noch offen bleiben der exakte Termin, Mindestpreis-Schutz bei sinkendem Cap, Übergangsbehandlung, Gleichstände und Extremfall-Reihenfolge.'),
 box('Der Maßstab','Gutes Management soll weiterhin Vorteile schaffen. Änderungen müssen für alle Teams langfristig tragfähig sein. Keine Regel ist allein deshalb beschlossen, weil sie in diesem Papier steht.')])
make('02_Anlage_A_Regelentwurf.pdf','Anlage A',a)
# Anlage B: one overview, one profile and two roster pages per team, every player.
b=cover('Anlage B','Sechs echte Kader','Was die neue Hauptvariante im eingefrorenen Modell für jedes Team bedeutet.')
b += [g(snapshot),g(transition),kpis([('SPIELER','206','Eindeutig gehalten'),('HEUTE',fmt(old),'Mio. Cap, Top 20'),('NEU 2027',fmt(C),'Mio. Cap, voller Kader')]),sub('So liest man die Tabellen'),g('Heute 2026: tatsächliches Gehalt und Top20-Anrechnung. Legacy 2027: vorläufige Gehälter bei heutigem Modell. Neu 2026: hypothetischer Preis auf Basis 2023–25. Neu 2027: Preise auf Basis 2024–26 bis W15; kein Wissen über 2027. Die Vertragsbehandlung der Altjahrgänge ist nur eine Testannahme. Alle Gehälter inklusive IR zählen vollständig.')]
step(b,'B · LIGAÜBERSICHT','Cap Space im Vergleich','Die neuen Regeln belasten den ganzen Kader – das gemeinsame Budget steigt aber ebenfalls.',[
 table(['Team','Heute 2026 Top20','Space heute','Neu 2026 voll','Space neu 2026','Legacy 2027 Space','Neu 2027 voll','Space neu 2027'],[[short(t),fmt(t['oldCurrent']),fmt(old-t['oldCurrent']),fmt(q['payroll']),fmt(q['space']),fmt(proj-t['oldProjected']),fmt(t['payroll']),fmt(t['space'])] for t,q in zip(teams,S26['teams'])],[92,57,55,61,60,61,61,60],True),
 bar_chart([short(t) for t in teams],['Legacy 2027 (Top20)','Reform 2027 (voll)'],[(t['oldProjected']/proj,t['payroll']/C) for t in teams],1.45),
 g('Das frühere 0,9-/3,5-%-Modell hätte bei unverändertem 2027-Kader 38 hypothetische Auto-Cuts erzeugt. Die neue Hauptvariante ergibt 13; mit einem zusätzlichen Schuld-Stress von 10 % des Caps 23. Der aktuelle 2026-Vergleich ergibt acht statt 34. Das ist keine prognostizierte Zahl zukünftiger Cuts.'),
 table(['Team','Regulär / IR','Top150 im Besitz','2026 Cuts','2027 Cuts','2027 +10 % Schuld'],[[short(t),f"{t['regular']} / {t['IR']}",t['top150Count'],len(q['outlook']['cuts']),len(t['outlook']['cuts']),len(t['stress10']['cuts'])] for t,q in zip(teams,S26['teams'])],[122,75,79,67,67,97])])
step(b,'B · LIGAÜBERSICHT','Warum sich die Cap-Belastung ändert','Der Cap Space ist nicht gleich der Summe neuer Spielergehälter.',[
 table(['Team','Legacy 2027 Space','Zusätzliche Anrechnung','Preisänderung','Cap u. Budget +','Neu 2027 Space'],[[short(t),fmt(proj-t['oldProjected']),fmt(sum(r['projected'] for r in t['rows'])-t['oldProjected']),fmt(t['payroll']-sum(r['projected'] for r in t['rows'])),fmt(C-proj),fmt(t['space'])] for t in teams],[112,79,88,77,76,75]),
 g('Mighty Giants: Das neue Salary zählt auch bisher nicht angerechnete Spieler, zusätzlich ändern sich Spielergehälter und Rookie-Verträge. Entscheidend ist, dass das Budget selbst von 440,28 auf 540,80 Mio. steigt. Dadurch ist der 2027-Space trotz deutlich höherer Gesamtanrechnung nur rund 14,43 Mio. niedriger gegenüber der Legacy-Projektion.'),
 table(['Team','2027 Top20 / 2 % Space','2027 Top25 / 2 % Space','2028 eingefroren Space'],[[short(t),fmt(t['top20PerfCapSpace']),fmt(t['space']),fmt(q['space'])] for t,q in zip(teams,S28['teams'])],[167,113,113,114]),
 note('2028 ist kein Forecast: Alterung und Vertragsablauf bei künstlich eingefrorener 2026-Leistung; die Draftklasse 2027 fehlt.'),
 g('Wenn wir 2027 lediglich den Kader erweitern, ändert sich bei unverändertem Kader kein Gehalt und kein Cap Space im heutigen Top20-System. Die volle wirtschaftliche Wirkung entsteht erst mit der Gesamtanrechnung.'),
 box('Übergang bleibt offen',transition)])
for t,q26,q28 in zip(teams,S26['teams'],S28['teams']):
 rr=sorted(t['rows'],key=lambda r:(-r['price'],r['id'])); lookup26={r['id']:r for r in q26['rows']}; top20={r['id'] for r in sorted(rr,key=lambda r:(-r['salary'],r['id']))[:20]};cuts=t['outlook']['cuts']; cset={r['id']:i+1 for i,r in enumerate(cuts)}
 sample=next((r for r in rr if cuts and r['id']==cuts[0]['id']),rr[5]); rookie=next((r for r in rr if r['fixed']),rr[-1]);cheap=rr[-1]; fee=sample['price']*.5; net=sample['price']-fee
 example=[rr[0],rookie,sample,cheap]; example=list({r['id']:r for r in example}.values())
 den=next(z for z in teams if 'Dennis' in z['team'])
 trade=(f'<b>Trade-Option:</b> {escape(sample["name"])} für Draftkapital zu Dennis. Isoliert und ohne Gegenspieler: Entlastung {M(sample["price"])}; eigener Space {M(t["space"]+sample["price"])}, Dennis {M(den["space"]-sample["price"])}. Nur wenn beide zustimmen; tatsächliche Gegenleistung offen.' if t['id']!=den['id'] else '<b>Trade-/FA-Option:</b> Barkley + Hurts + Higgins hätten zusammen 86,85 Mio. gekostet; der Space würde auf 65,97 Mio. sinken, Kader auf 33 reguläre Spieler steigen. Keine garantierte Verfügbarkeit.')
 step(b,'B · TEAMPROFIL',escape(t['team']),f'{t["regular"]} reguläre und {t["IR"]} IR-Spieler. {50-t["regular"]} reguläre Plätze frei unter dem Vorschlag.',[
  kpis([('HEUTE SPACE',fmt(old-t['oldCurrent']),'Mio. · Top20'),('NEU 2027 SPACE',fmt(t['space']),'Mio. · voller Kader'),('OUTLOOK',str(len(cuts)),'hypothetische Auto-Cuts')]),
  table(['Spieler','Heute 2026','Legacy 2027','Neu 2027','Hintergrund'],[[r['name'],fmt(r['salary']),fmt(r['projected']),fmt(r['price']),r['reason']] for r in example],[165,74,78,78,112]),
  sub('Drei getrennte Handlungsoptionen'),para(f'<b>Halten / Entwicklung:</b> {50-t["regular"]} freie reguläre Plätze; sieben eigene Picks würden rechnerisch {50-t["regular"]-7} freie Plätze lassen, bevor Trades, Cuts und IR-Wechsel hinzukommen. Der Cap muss die zusätzlichen Preise decken.'),
  para(f'<b>Freiwilliger Cut:</b> {escape(sample["name"])} bei beispielhaft 50 % Gebühr: {M(fee)} Dead Cap, {M(net)} Nettoentlastung; Space danach {M(t["space"]+net)}. Die tatsächliche Gebühr hängt von überstandenen Deadlines ab. Keine historische Schuld festgesetzt.'),
  para(trade),sub('Hypothetische Deadline ohne Altschulden'),
  table(['Auto-Cut in Reihenfolge','Salary = Nettoentlastung','Restlast'],[[c['name'],fmt(c['salary']),fmt(c['remainingBurden'])] for c in cuts] or [['Keine','0',fmt(t['payroll'])]],[230,144,133],True),
  note(f"""Nach Reset Space {M(t["outlook"]["afterResetSpace"])}; mit zusätzlicher hypothetischer 10%-Schuld {len(t["stress10"]["cuts"])} Cuts. 2026: {len(q26["outlook"]["cuts"])} Cuts ({', '.join(escape(z['name']) for z in q26['outlook']['cuts']) or 'keine'}); 2028 eingefrorener Space {M(q28["space"])}. Jede Option ist ein unabhängiges What-if, kein Rat.""")])
 # Two explicit pages ensure no table overflow. Each salary line is included once.
 for start in range(0,len(rr),22):
  chunk=rr[start:start+22]
  step(b,'B · SPIELERTABELLE',escape(t['team']),f'Spieler {start+1}–{start+len(chunk)} von {len(rr)}, nach neuem 2027-Salary sortiert.',[
   table(['Spieler','Pos / Status','Heute Salary','Heute zählt','Legacy 27','Neu 26','Leistung 27','Neu 27','Δ 27','Modus / Cut'],[[r['name'],r['pos']+' / '+('IR' if r['reserve'] else 'R'),fmt(r['salary']),fmt(r['salary'] if r['id'] in top20 else 0),fmt(r['projected']),fmt(lookup26[r['id']]['price']),fmt(r['performance']),fmt(r['price']),change(r['price']-r['projected']),('Fix' if r['fixed'] else 'Cut-F' if 'Cut-Floor' in r['reason'] else 'NFL-F' if 'NFL-Floor' in r['reason'] else 'P')+(f' J{r["age"]}/{r["term"]}' if r['floor'] is not None else '')+(' / #'+str(cset[r['id']]) if r['id'] in cset else '')] for r in chunk],[105,43,45,45,46,46,46,46,40,45],True),
   note('Mio.; R = regulär inkl. ehem. Taxi, IR = Reserve; Fix = Festvertrag, Cut-F = ursprünglicher Rookie-Floor nach Cut, NFL-F = NFL-Floor, P = Leistungsgehalt inkl. Mindestregel. Leistung 27 = abrechenbarer Performance-Preis (inkl. allgemeines Minimum), Neu 27 = Vertrags-/tatsächlicher Preis. Δ = neu 2027 minus Legacy 2027. # = hypothetischer Auto-Cut-Rang. Heute zählt nur Top20.'),
   box('Kader gesamt',f'Heute Gehälter {M(sum(r["salary"] for r in rr))}, angerechnet {M(t["oldCurrent"])}. Neu 2026 vollständig {M(q26["payroll"])}, neu 2027 vollständig {M(t["payroll"])}; alle {t["n"]} Spieler einschließlich IR.'),
   note(snapshot)])
make('03_Anlage_B_Sechs_Kader.pdf','Anlage B',b)
# Anlage C: strategic experiments
c=cover('Anlage C','Strategische Freiheit','Konkrete Entscheidungen und Zielkonflikte – bei einem gemeinsamen Budget.')
c += [g(snapshot),g('Nicht jede Strategie ist gleich gut für jeden Manager. Das Ziel ist, verschiedene plausible Wege zu eröffnen und ihre wirtschaftlichen Folgen zu zeigen, nicht einen bestimmten Kaderbau zu empfehlen.'),sub('Vier Wege'),g('Win-now: mehr Salary im Kern, weniger Reserve. Ausgewogen: ein starker Kern und mehrere Rookie-Jahrgänge. Entwicklung: mehr tiefe Projekte und günstigere Spitzenpositionen. Rebuild: künftige Chancen und freie Liquidität statt maximal aktueller Stärke.')]
step(c,'C · GLEICHES BUDGET','30, 35, 40 oder 45 Spieler?','Referenz 35 Spieler; immer derselbe 2027-Cap von 540,80 Mio.',[
 corechart(),Spacer(1,10),table(['Kader','Rookie-Budget','Weitere Reserve','Budget 17 Kern','Kern pro Spieler','vs 35'],[[r['n'],fmt(r['rookieBudget']),fmt(r['reserveBudget']),fmt(r['coreBudget']),fmt(r['coreMean']),change(r['coreBudget']-REF['scenarios'][str(C)][1]['coreBudget'])] for r in REF['scenarios'][str(C)]],[57,89,90,90,95,86]),
 g('17 etablierte Nicht-Kicker aus dem Top102-Referenzmarkt kosten 452,27 Mio.; Kicker 12,25 Mio., weitere etablierte Reserven im Mittel 6,80 Mio. Ein 30er könnte sich den Referenzkern leisten; beim 35er fehlen 20,08, beim 40er 48,81 und beim 45er 82,83 Mio.'),
 g('Beispiel für mehr Kernbudget: Breece Hall (16,92) gegen Derrick Henry (42,30) wäre +25,38 Mio.; Jakobi Meyers gegen DeVonta Smith +7,69. Umgekehrt könnten Higgins gegen Waddle und Smith gegen Meyers zusammen rund 27,54 Mio. für Entwicklung freisetzen. Nur Preisbeispiele, keine Trade- oder Leistungsempfehlung.'),
 note('Rookies mehrere Jahrgänge, stabile Anker und modellierte Verteilung R1/R2–3/R4+; keine gemeinsamen realen Drafts.')])
step(c,'C · INJURY REPLAY','Ist ein 25-Star-Kader zu stark?','Ein gutes Team auf dem Papier muss auch die Spieltage überstehen.',[
 table(['Strategie','Space Mio.','Einsetzbar Ø','Mit Nicht-K-Lücke','Bestball P/W','Proj.* P/W'],[[lab,fmt(r['headroom']),N(r['avgActive']),N(100*r['hasNonKGap'])+' %',N(r['best']),N(r['projection'])] for lab,r in zip(['25 Elite / 1 K','25 Elite / 2 K','20 Elite + 10','20 Elite + 15','20 Elite + 15, Reserve'],WK['results'].values())],[137,70,75,80,73,72]),
 g('Der 25er ist punktestark. Er hat aber nur etwa 2,58 Mio. freien Raum und durchschnittlich 19,10 einsetzbare Spieler pro Woche. 53 % hatten mindestens einmal keine vollständige Nicht-Kicker-Aufstellung. Die 35er mit 20 Elite-Spielern erreichten 42,4 % und 23,95 Mio. freien Raum; ihre mittlere Zahl Nicht-Kicker-Lückenwochen war allerdings ähnlich.'),
 g('Woche 10 in einem 25er-Beispiel: Trotz 13 aktiver Spieler waren zwei FLEX leer – vier QB, zwei RB, vier WR, zwei TE und ein K standen zur Verfügung. Positionspassende Tiefe ist entscheidend, nicht nur die Zahl der Gesunden.'),
 g('Ein 8-Mio.-Ersatzspieler kostet bei 2,58 Mio. Space 5,42 Mio. neuen Überzug. Bei 23,95 Mio. Space verbleiben 15,95 Mio. Ein freiwilliger Cut eines 10-Mio.-Spielers mit 50 % Gebühr gibt nur 5 Mio. frei.'),
 note('*Projektion wählt unter tatsächlich Teilnehmenden (Orakel). 2.500 unabhängige Kader, W1–15 2026; keine H2H-/Titelsimulation, keine Transaktionen. Ein Kicker gegenüber zwei hat auch unterschiedliche Positionsquoten.')])
step(c,'C · ROOKIE-STRATEGIE','Vom Pick zum Vertragsvorteil','Der Draftpreis ist nicht der spätere Leistungswert.',[
 table(['Spieler','Start 3,5 % alt','Start 2 % neu','Neu 2027 Preis','Neu 2027 Leistung'],[[n,a,b,fmt(ALL[n]['price']),fmt(ALL[n]['performance'])] for n,a,b in [('Ashton Jeanty','14,50','8,30'),('Jeremiyah Love','14,11','8,10'),('Jaxson Dart','5,34','3,44')]],[161,89,89,84,84]),
 g('Love: Drei Jahre bei unverändertem Vertrag kosten in der neuen Kurve 8,10 / 10,13 / 12,15 Mio., in der alten 14,11 / 17,64 / 21,17. Jeanty und Dart illustrieren einen möglichen Steal gegenüber dem Leistungswert. Eine Verletzung oder schwache Entwicklung kann dagegen einen Festvertrag überteuert erscheinen lassen.'),
 g('Späte Picks haben geringere Startpreise und längere Laufzeiten. Der Trade eines günstigen Rookies überträgt seinen Vertrag. Der Cut beendet ihn und löst bei freiwilliger Abgabe Dead Cap aus. Ein später Add kann den günstigen Festvertrag nicht wiederherstellen.'),
 rc_chart(),note('Die lineare Vergleichsform kostet mit denselben Draftpositionen und dem 2-%-Maximum mehr in der Mitte; derzeit Potenzkurve bevorzugt, keine verpflichtende Linearisierung.')])
step(c,'C · WIRTSCHAFTEN','Zwei Entscheidungen statt einer','Was ein freiwilliger Cut oder erneutes Überziehen für den Spielraum bedeutet.',[
 g('Normierter Cap 100: Belastung 90 → 120 → 105 → 115. Es entstehen erst 20, dann weitere 10 Mio. Schuld. Der Manager hat jetzt 15 Mio. laufenden Überzug und 30 Mio. gebuchte Schuld, also 45 Mio. Überhang für die Deadline.'),
 table(['Gelegenheit','Auswirkung'],[['Freiwilliger Cut 20 Mio., 50 %','10 Mio. Cut-Dead-Cap, netto 10 Mio. Entlastung.'],['Trade ohne Rückspieler 20 Mio.','20 Mio. Entlastung Verkäufer, 20 Mio. Belastung Käufer. Vertrag bleibt bestehen; Käufer prüft seinen eigenen Cap.'],['Auto-Cut 20 Mio.','20 Mio. Nettoentlastung ohne zusätzliche Gebühr. Bereits gebuchte Schuld wird nicht gestrichen, bevor die Deadline abgewickelt ist.']],[208,299]),
 g('Ein Championship Run kann den Spielraum bewusst verbrauchen, ein Rebuild kann günstige Entwicklungsverträge und Draftkapital aufbauen. Ein teures, alterndes Team ist nicht zwangsläufig schlecht; es hat aber weniger finanzielle Optionen.'),
 box('Den Unterschied sehen', 'Die App soll vor einer Transaktion nicht nur das Spielergehalt, sondern die neue Buchung, Nettoentlastung, den verbleibenden Space und die hypothetische Deadlineliste anzeigen. Die Manager rechnen nichts selbst.')])
step(c,'C · GEMEINSAMER MARKT','Warum Liquidität zählt','DennisLACards als Beispiel für den Wert von freiem Budget.',[
 table(['Hypothetisch freier Spieler 2027','Salary Mio.'],[['Saquon Barkley','29,48'],['Jalen Hurts','25,46'],['Tee Higgins','31,91'],['Summe','86,85']],[340,167]),
 kpis([('VORHER SPACE','152,82','Mio.'),('NACH 3 ADDS','65,97','Mio. ohne neue Schuld'),('KADER','33','regulär von maximal 50')]),
 g('Wenn die hypothetische Deadline abgewickelt und diese Spieler tatsächlich im gemeinsamen Markt verfügbar wären, könnte Dennis sie wirtschaftlich aufnehmen. Andere Manager können ebenfalls um sie konkurrieren oder sich durch eigene Trades und Cuts Raum verschaffen. Es gibt keine zugesicherte Zuteilung.'),
 g('Der Wert wirtschaftlicher Disziplin über das Jahr liegt in der Handlungsfähigkeit: Ein Team mit freiem Budget kann Chancen nutzen, während ein Team ohne Budget zuerst abwägen muss, wie es Platz schafft. Das ist keine Bewertung einzelner Manager oder ihrer bisherigen Entscheidungen.'),
 g('Eine hohe Gebühr beim freiwilligen Cut kann auch zum Abwarten verleiten; die automatische Deadline soll dennoch glaubwürdig durchsetzbar sein. Über die genaue Free-Agent-Abwicklung und Reihenfolge gelten die bestehenden Regeln bis zu einer expliziten Änderung.'),
 note('26.12. Snapshot, 2027-Preise, keine historischen Schulden; reale Verfügbarkeit, Akzeptanz und zukünftige NFL-Leistung unbekannt.')])
make('04_Anlage_C_Strategiebeispiele.pdf','Anlage C',c)
# D: retain explicitly historical multi-year evidence from prior renderer, then CP8.22 findings.
d=cover('Anlage D','Forschungsbericht','Historische Evidenz und neue gezielte Top-25-Validierung.')
d += [g('CP8.22 ist die neue Forschungspräferenz: reiner Performance-Marktindex Top150 / sechs, Faktor 1,0, Rookie-Maximum 2 %, volle Anrechnung. Ältere Langzeitsimulationen bleiben unverändert in ihrer jeweiligen Preis- und Regelwelt. Sie belegen nicht die Langzeitwirkung der neuen Kombination.'),g(snapshot),g('Breite Alternativsuche abgeschlossen. Die gezielte Langzeitprüfung der neuen Hauptvariante im direkten Vergleich Top20/25/30 ist noch offen; keine kausale Titelprognose.')]
addpage(d,page_story('D · Methodik','Wie die Forschung Entscheidungen trennt')+[table(['Stufe','Fragestellung','Interpretation'],[['CP7b–d3','Marktmechanik, Mehrjahresmodelle, Kadersättigung, Vergleich S0/A/B/C','Synthetische Kader und Karrierepfade; keine echten Trade-Akzeptanzen.'],['CP7e–f / CP8.0–2','Qualität, Aktivität, Kaderbesitz, Persistenz; Reproduktion','Gekoppelte Karrierepfade und vertauschte Starts; Starterindex, keine Titelchance.'],['CP8.3–6','Finanzachsen, Übergang an realen Rosters, Einführungsfaktoren','Alte W15-Daten/30er-Draftkurve; keine heutigen Regeln.'],['CP8.7–14','Cap-Scope, Cut-Dead-Cap-Tenure, Überzug, Rookie-Fixpreis, 50 Plätze','Isolierte und teilweise ungekoppelte Schichten; High-Water statt Einzelbuchung.'],['CP8.15–18','Integrierte Langzeitpfade, Entwicklung, Rookie-Floor und Laufzeiten','Synthetisch; 50 ohne extra IR, High-Water, 30-Pick-Preise/Pflichtpicks.'],['CP8.19','Reale Kader, Auto-Cut-Gebühr, Stress','206 aktuelle Spieler, alte A-T1-Preise isoliert.'],['CP8.20','42er-Kurve mit 3,5 % und Faktor 0,9; Einzel-Ledger, fee-free Outlook','Historische Preiswelt.'],['CP8.21–22','2-%-Kurven, echter Wochen-Replay, Top25 reiner Performance-Cap','Neue Hauptvariante; keine mehrjährige Gesamtvalidierung.']],[120,198,189]),para('Vorab festgelegte Langzeit-Robustheit: fünf Seeds (11, 29, 47, 83, 101), beide 5-/10-Jahresfenster, Vorzeichen bei mindestens 4/5 Seeds, Unterschiede unter 2 Starterindexpunkten gleichwertig. Nicht alle späteren Checks haben diese Matrix; die gezielten Recheninvarianten messen technische Konsistenz, keine Robustheit sportlicher Kausalität.')])
addpage(d,page_story('D · Evidenz','Was die Langzeitforschung zeigt')+[table(['CP8.2 (5 Seeds)','S0','S0-45','A','B'],[['Langzeit-Skill J6–10','14,2','13,6','10,9','11,2'],['Nachwirkung nach 5 J.','45 %','22 %','22 %','12 %'],['Waiver-Aktivität, Ø Qualität','13,5','10,3','12,8','12,1']],[215,73,73,73,73]),small('CP8.2 frühere A/B-Varianten, Punkte pro Spiel gegenüber Mittel übriger fünf; eine modellierte Wirksamkeit, keine gemessenen realen Titelquoten.'),table(['CP8.15 (Basiswelt)','S0-50','A-50','A-cut','A-pen'],[['Legale 10y-Pfade (von 5)','5','5','5','4'],['Ø Kader','48,8','43,5','37,0','31,9'],['Cap-Cuts / Liga / Jahr','4,3','45,4','53,1','61,9'],['Deadline-Schuld % Cap','0','0','8,5','20,8'],['Besitzvorteil J1–5 / J6–10','14,1 / -1,7','16,5 / 6,1','11,4 / 3,5','9,8 / 0,5'],['Skill J6–10, 3 Checks','24,5','23,1','15,8','12,8']],[192,78,79,79,79]),small('CP8.15 100 %-High-Water mit alter Gebühr; vier von 115 Gesamtläufen scheiterten, späte Pen-Stichprobe nur drei gepaarte Seeds. Nicht mit CP8.22 gleichsetzen.'),para('Die Forschung findet weiter positive Qualitätsvorteile; eine geringere Persistenz wird als begrüßenswerter Trade-off diskutiert. S0-50 bleibt eine ernsthafte Alternative: kein belastbarer allgemeiner Sieg der Vollreform. Ganzjähriger wirtschaftlicher Druck erzielt die gewünschte Opportunitätswirkung, kann aber Entwicklung und Erholung einschränken.')])
addpage(d,page_story('D · Evidenz','Entwicklung, Vertragsdauer und Schuld')+[table(['Checkpoint','Befund','Wichtiger Vorbehalt'],[['CP8.16 55/55 legal','0,9 mixed: 91,4 % R3–5 bis Ende J3; S0 patient 91,1 %. Ø Kader 37,6; 45,94 Cap-Cuts/Liga/Jahr.','Entwicklungsgewicht synthetisch; 50 ohne extra IR; High-Water. Kein Beweis guter Scouts.'],['CP8.17 25/25 legal','Längere R4/R5: J4 R4 67,1 statt 44,3 %; J5 R5 51,1 statt 17,2 %.','Damalig auch UDFA-Festverträge, später überholt. Kein realer Markt.'],['CP8.18 35/35 legal','N7 Ø 43,55 Spieler; R6/R7 J5 50,6/37,8 % gehalten. Aktivitätsdelta C5 +6,07 / N7 +0,78; ohne Überzug +4,62.','30er Kurve / Pflichtpicks und 100%-High-Water; 50 ohne IR. 42 / freiwillig NICHT getestet.'],['CP8.19 echte Kader','A-T1 ohne Schuld 56/42/34 Auto-Cuts (regel/halb/frei), mit historischen Cut-Schulden 86/58/46.','Alte Preiswelt. Fee-free verhindert Kaskade, erzeugt Warteanreiz.']],[131,207,169]),h('Gezielte weitere Validierung'),para('Die Frage ist jetzt die Plausibilität des zur Diskussion gestellten Pakets und seines Übergangs. Ein gezielter 5-/10-Jahres-Vergleich Top20/25/30 mit neuer Preisbasis und neuem Ledger bleibt offen; keine breite Suche. Die neue einzeln verursachte Zusatzschuld kann deutlich höher als der High-Water-Test werden; die Langzeitwirkungen der endgültigen Kombination sind nicht gezeigt.')])
step(d,'D · CP8.22','Was die neue Preiswelt verändert','Vergleich aktueller eingefrorener Kader – keine rückwirkenden Schuldzuweisungen.',[
 table(['2027-Schattenmodell','Cap','Auto-Cuts'],[['CP8.20: 0,9 und 3,5 %',fmt(S['oldReformCap']),sum(t['oldReformCuts'] for t in teams)],['2 % und reiner Top20',fmt(S['cap20']),sum(t['top20PerfCapCuts'] for t in teams)],['2 % und reiner Top25',fmt(C),sum(len(t['outlook']['cuts']) for t in teams)],['Top25 plus 10 % Schuld',fmt(C),sum(len(t['stress10']['cuts']) for t in teams)]],[288,110,109]),
 table(['Kurve','Kosten pro Team Jahr 1 (Mio.)'],[['3,5 % Potenz','34,17'],['2,70 % Potenz','27,85'],['2,22 % Potenz','24,06'],['2,00 % Potenz','22,32'],['1,90 % Potenz','21,53'],['2,00 % linear','35,06']],[253,254]),
 note('30 echte Picks 2026 und 12 hypothetische späte NFL-undrafted Picks; historische Vorjahresanker. Die Summe ist nicht die tatsächliche nächste Rookie-Klasse.'),
 g('Die abgesenkte Startkurve und großzügigere, vertragsunabhängige Cap-Basis reduzieren den unmittelbaren Anpassungsdruck. Die obere Preisgrenze ist nun unabhängig von der Anzahl der Fixverträge; 150 reine und minimumergänzte Performance-Preise stimmen im eingefrorenen W15-Index überein.'),
 g('206 eindeutig gehaltene Spieler, alle sechs aktuelle und projected Top20-Summen abgeglichen. Der Swift-Trade ist im 26.12.-Snapshot enthalten. Der frühere 25.12.-Stand bleibt im Forschungsarchiv erhalten.')])
step(d,'D · CP8.22','Wochen-Replay: Methodik und Grenzen','Reale Wochenfakten, künstliche Portfolios, ausdrücklich kein tatsächlicher Liga-Draft.',[
 g('Vorab-Preisgrundlage 2023–25; NFL-Roster-Evidenz Woche 1. 500 zulässige unabhängige Portfolios je Modell, Seed 1344, insgesamt 2.500; Positionsquoten und Preisgrenzen vorab. 25er fast vollständig investiert, 30/35er mit 3–6 % Reserve, vorsichtiger 35er mit noch mehr.'),
 table(['Portfolio','Ø Nicht-K-Lückenwochen','≥1 Nicht-K-Lücke','Ø beliebige Lückenwochen','Bestball'],[[lab,N(r['weeksMissingNonK']),N(100*r['hasNonKGap'])+' %',N(r['weeksMissing']),N(r['best'])] for lab,r in zip(['25/1 K','25/2 K','20+10','20+15','20+15 Reserve'],WK['results'].values())],[130,99,97,102,79]),
 g('Teilnahme durch Snap oder Score belegt; Bye nach Spielplan, Out-Verletzungsberichte separat, RES/R01 getrennt ohne Diagnose, sonstige und unklare Abwesenheiten getrennt. 25/1K im Mittel 5,90 nicht einsetzbare Spieler: 1,17 Out, 1,48 RES/R01, 1,60 Bye, 1,40 sonstige, 0,25 unbekannt.'),
 g('Bestball ist rückblickend optimal; die Projektion wählt nur unter tatsächlichen Teilnehmern und besitzt damit ein Teilnahme-Orakel. Die Kader sind nicht gemeinsam draftbar, es gibt keine tatsächlichen Transaktionen oder Ersatzkäufe, keine H2H- oder Titelwahrscheinlichkeit. Die 25er-Strategie ist konkurrenzfähig, aber nicht eindeutig dominant. Eine Saison ist keine Robustheitsgarantie.'),
 note('Quelle Main 45f541f3: Wochenroster, Snap counts, Verletzungsberichte, Schedule, PlayerWeekFantasy. Eingabefakten und Blob-SHAs in weekly_inputs.json.gz.')])
step(d,'D · VALIDIERUNG UND QUELLEN','Nachvollziehbarkeit und Grenzen','Die neue Hauptvariante muss auch langfristig und operativ tragfähig sein.',[
 table(['Achse','Stand CP8.22'],[['Entlastung','Auto-Cuts fee-free; freiwillig Nettoeffekt abhängig von Tenure.'],['Käuferkosten','Dennis Beispiel 86,85 Mio.; nicht tatsächlich ausgeführt.'],['Kaderplätze','206 reale Spieler, volle Anrechnung; Replay unabhängige Portfolios.'],['Schuld','Freeze 0; zusätzlicher 10%-Stress; keine vollständige historische Ledger-Rekonstruktion.'],['Vollzug','Vollständige Schuld vor Reset; Extremfall Kader leer. Keine Folgejahr-Schuld unterstellt.']],[157,350]),
 g('Der geschützte Nordstern bleibt unverändert. Ziel 1–3: langfristige Aufholbarkeit und fortbestehender Skill-Vorteil müssen im gezielten 5-/10-Jahresvergleich Top20/25/30 unter der neuen Kombination geprüft werden. Ziele 4/5: Budgettrade-offs und Kaderfreiheit sind im aktuellen Szenario plausibel. Ziel 6: App- und Sleeper-Vollzug noch zu prüfen.'),
 sub('Reproduzierbare Quellen'),para('Issue #1344; Draft PR #1576; Research-Branch research/1344-cp6i-starter-ceiling-20261119. Kanonische Dokumente: league-philosophy.md; league-economy-redesign-options.md; Liga-Papiere 23./25.12.; Benchmark CP8.5, CP7 bis CP8.20. Jüngste Fortschreibung: benchmark/cp8_22/README.md.'),
 note('CP8.22: curve_results.json.gz, weekly_result.json.gz, weekly_inputs.json.gz, cp8_22_live_top25.json.gz, reference_rosters.json und zugehörige Python-Skripte. Kader-Blob 444f1402cf2b93dd304fcdf31c3275dcf158bd29; Outlook c25d3c2130ef04c3d4e3f997742ba39f5be58331; W15-Preisinput 8ef2ea8a1e080bb4de02ad9e702d1948b7149358.'),
 box('Vor Inkraftsetzung','Übergang, dynamischer Undrafted-Floor, Gleichstände/Extremfall, exakte Stichtage und automatisierte Buchung prüfen. Unabhängige Modell- und Terminentscheidung aller Manager. Kein produktiver Edit.')])
make('05_Anlage_D_Forschungsbericht.pdf','Anlage D',d)
# E: technical spec including the raw P distinction.
e=cover('Anlage E','Technische Regelspezifikation','Rechenparameter, Ledger und Vollzug – getrennt vom Manager-Lesepfad.')
e += [table(['Status','Bedeutung'],[['Geltend','30 reguläre Plätze, 5 IR, 2 Taxi, 5 Rookie-Runden, Salary-v1, Top20-Anrechnung.'],['Reformpräferenz','Roberts Forschungspräferenz CP8.22: 50 + 5 IR, volle Anrechnung, 7 Runden, Top25 reiner Performance-Index, Faktor 1,0 und 2 % Rookie-Maximum.'],['Annahme/offen','Schattenverträge, Undrafted-Floor-Dauer, dynamischer Underfloor, exakte Stichtage, Tie-Break/Fallback, Einführung und Vollzug.']],[139,368]),g('Modellwahl und Zeitpunkt getrennt abstimmen. Die bisherige Deadline 2026 war 30.06., 23:59:59 UTC. Freie Trades in Saison; keine Trade Deadline. Keine neue produktive Regel, keine Änderung von Draftorder oder Nordstern.')]
step(e,'E · 1 / PERFORMANCE','Reine Leistung und tatsächlicher Preis','Technischer Forschungsstand CP8.4 / CP6r, übernommen in CP8.22.',[
 para('Je Saison: 0,5 × Fantasy-Punkte pro möglichem Spiel + 0,5 × Punkte pro gespieltem Spiel. Dreijahresmittel mit Floor aus der höchsten dieser drei Saisonleistungen (je nach Position dieses Maximums in der Historie 17 %, 33 %, 50 %). Positional Criticality: je Positionsrang 0,75 + 0,5 × min(Kritikalität/8,4417; 1), auf den Leistungswert angewendet. Rangkurven im CP8.20-Rechenkern.'),
 para('q = (3-Jahres-Leistung × Kritikalitätsfaktor) / 20. Reine Performance P = 50 Mio. × q^1,5 bis q = 1, darüber linear 50 Mio. × (1 + 1,5 × (q−1)). Abrechenbarer Performance-Preis = max(P; allgemeines Minimum + 0,5 × P).'),
 table(['NFL-Jahr','1','2','3','4','5–7','8+'],[['Minimum, % Vorjahres-Cap','0,25','0,30','0,35','0,40','0,45','0,50']],[157,58,58,58,58,58,60]),
 sub('Cap-Basis und einseitige Kopplung'),para('C = 1,0 × Summe der 150 höchsten reinen P aller Marktspieler / 6. 150 = 6 × 25. Rookie-Festpreise, Rookie-Floors und allgemeine Mindestaufschläge zählen nicht in diesen Index; Kicker sind nicht ausgenommen. Der Cap wird für den Zyklus eingefroren. Der Vorjahres-Cap bestimmt neue Rookie-Preise, nicht umgekehrt.'),
 para('2027: 540.802.711; 2026: 529.124.137. In W15 sind die reinen P und minimumergänzten Preise der Top150 identisch; die gespeicherte Spalte performance für Einzelspieler enthält dagegen den abrechenbaren Performance-Preis inklusive allgemeiner Mindestregel.'),
 note('Dollar-Rundung im Rechenkern; vor Implementierung Preisstichtag, Population, Rundungs-/Tie-Break-Konvention veröffentlichen.')])
step(e,'E · 2 / ROOKIE','42er-Kurve und feste Staffel','Potenzkurve statt linearer Kurve ist hier die aktuelle Präferenz.',[
 rc_chart(),para('f(r,n) = 0,003 + 0,017 × (1 − (r−1)/(n−1))^3,5; bei Nicht-Draft 0,0025. Fantasy n = 42; NFL n = tatsächlich gedraftete QB/RB/WR/TE im jeweiligen Jahr, sortiert nach NFL-Overall-Pick. Startbasis = Vorjahres-Cap × (0,65 × Fantasy-Anteil + 0,35 × NFL-Anteil). Fällige Jahresstufe = Startbasis × 1/1,25/1,5/1,75/2.'),
 table(['Pick','Fantasy-Kurve','Fantasy-Komponente Mio.','Startintervall Mio.','Term'],[[i,N(100*curve(i))+' %',fmt(old*curve(i)),fmt(old*(.65*curve(i)+.35*.0025))+'–'+fmt(old*(.65*curve(i)+.35*.02)),[3,3,3,4,4,5,5][(i-1)//6]] for i in [1,6,7,12,13,18,19,24,25,30,31,36,37,42]],[60,102,115,142,88],True),
 note('Demonstrationsanker 428,89 Mio. Vollständige 42er-Kurve in curve_results.json.gz. Ausgelassene Picks verschieben nominale Positionen nicht.')])
step(e,'E · 3 / VERTRÄGE','Festpreis und Floors','Rookie-Verträge sind vom Marktindex getrennt.',[
 table(['Spielertyp','Vor Ablauf','Nach Ablauf'],[['Fantasy-gedraftet','Fixe Staffel ab Originaljahr; Dauer 3/3/3/4/4/5/5. Trade erhält Preisstufen.','Abrechenbare Performance.'],['Nach Cut','Fixvertrag unwiderruflich beendet; max. aus abrechenbarer Performance und ursprünglicher Jahresstufe.','Abrechenbare Performance.'],['Fantasy-undrafted','Kein Festvertrag, max. aus abrechenbarer Performance und NFL-Floor. Test: 3 Jahre.','Abrechenbare Performance.']],[128,245,134]),
 g('Gehaltspfad bei 4 Mio. Startpreis: 4 / 5 / 6 / 7 / 8 Mio. pro Jahr; endet bei R5 nach Jahr 4. Trade überträgt verbleibende Stufen unverändert, Cut in J2 beendet die Fixierung, Floor 5/6/7 bleibt in J2/3/4. Kein Neustart.'),
 g('Fantasy-undrafted: Start-Floor nur NFL-Komponente (100 % statt 65/35). Bei NFL-undrafted 0,25 %; Staffel und originaler Zeitraum. Bei stabilen Ankern 0,25 / 0,3125 / 0,375 % gegenüber regulär J4 mit 0,40 %. Dynamische Untergrenze bei sinkendem Cap offen; kein Deckel für echte Leistungsentwicklung.'),
 box('Übergang',transition+' Alternativen: nur neue Jahrgänge, historisches 30er-Grid oder andere Behandlung alter Cuts. Diese waren mit älteren Parametern in CP8.20 getestet; finale Übergangstests noch zu bestätigen. Keine historische Schuld nachbuchen.')])
step(e,'E · 4 / LEDGER','Freiwilliger Cut und Überzug','Transaktionen atomar bewerten; keine rekursive Schuld.',[
 table(['Durchstandene Deadlines','0','1','2','3+'],[['Cut-Dead-Cap (% Salary)','50','30','15','5'],['20 Mio. Cut: Schuld','10','6','3','1'],['Nettoentlastung','10','14','17','19']],[227,70,70,70,70]),
 para('Trade ohne Cut-Gebühr, Bundle aller Zu-/Abgänge, Haltedauer im neuen Team neu, bestehende Schulden beim alten Team. Floor und Festvertragszustand global am Spieler, Dead Cap teambezogen.'),
 para('E = max(0, volle Payroll + gebuchtes Cut-Dead-Cap − Cap). Für jede abgeschlossene selbst verursachte Transaktion: neue Überzugsschuld = max(0, E nachher − E vorher). Überzugsschuld selbst nicht in E. Keine Erstattung bei sinkendem E, kein neues Debt bei unveränderter Belastung. Repricing ist keine selbst verursachte Transaktion.'),
 table(['Belastung vorher','Nachher','Neu','Gebucht','Alt High-Water'],[[90,120,20,20,20],[120,105,0,20,20],[105,115,10,30,20],[115,115,0,30,20],[115,90,0,30,20],[90,110,10,40,20]],[125,95,95,95,97]),
 note('Normierter Cap 100; neue kumulierte Schuld 40 statt früherer High-Water-Variante 20. Alte Simulationen bleiben mit ihrer ursprünglichen Methode gekennzeichnet.')])
step(e,'E · 5 / DEADLINE','Outlook, Cut-Reihenfolge, Reset','Vollständige aktuelle und gebuchte Belastung berücksichtigen.',[
 table(['Schritt','Mechanik'],[['Vor Deadline','Volle Payroll + Cut-Dead-Cap + Überzugsschuld. Hypothetische Liste berechnen.'],['Mechanik','Jeweils sechsthöchstes Salary entfernen, bis Belastung ≤ Cap. Kein zusätzliches Cut-Dead-Cap oder Überzugsdebt.'],['Extremfall','Wenn nur fünf Spieler verbleiben, auch diese gefährdet. Test-Fallback absteigend; Gleichstände und finale Ordnung offen.'],['Nach Abwicklung','Fällige Schulden vollständig berücksichtigt, dann Reset. Modell-Hard-Failure: auch vollständiger Kaderverlust und Restüberhang vor Reset möglich.'],['Nächster Zyklus','Neue Jahrespreise, neuer Cap, Haltedauer je überstandener Deadline fortschreiben.']],[150,357]),
 g('Outlook zeigt Stichtag, aktuelle Gehaltslast, bereits gebuchte Schuldarten, Rangliste, Nettoentlastung je Cut, Restlast und Restüberhang, besonders sichtbare Warnung sobald die ersten fünf gefährdet sind. Keine erfundene Risikowahrscheinlichkeit.'),
 sub('Vor Einführung noch festzulegen'),para('Exakter Termin vor Rookie Draft; Preis-/Cut-/Schuldstichtag und atomare Transaktionsereignisse; Provider-Korrektur/Reversal; gehandelte und ausgelassene Picks; Tenure am ersten Reformtermin; IR-Berechtigung; NFL-Ausgang; Fallback und Sleeper-Commissioner-Vollzug. Keine zusätzliche In-Season-Sperre.'),
 box('Abnahme','Reproduzierbare Shadow-Preisliste und Outlook, gezielter Langzeitvergleich, gemeinsame Prüfung durch Marcel/Robert, dokumentierte Ligaentscheidung über Modell und Zeitpunkt. Kein Merge oder produktiver Edit.')])
make('06_Anlage_E_Technische_Regelspezifikation.pdf','Anlage E',e)
writer=PdfWriter()
for file in files:writer.append(str(file),outline_item=file.stem)
combined=OUT/'00_Salary-Reform_2027-2028_Gesamtpaket.pdf';writer.write(str(combined));writer.close()
print('Created',*[str(p) for p in [combined,*files]],sep='\n')
