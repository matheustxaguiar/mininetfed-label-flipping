"""Gera guia didático em seis páginas. Dependência adicional: reportlab."""
from pathlib import Path
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image, KeepTogether
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import mm

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'pdf/Resumo_Didatico_MininetFed2.pdf'
FONT=Path('/usr/share/fonts/truetype/dejavu')
pdfmetrics.registerFont(TTFont('Guide',str(FONT/'DejaVuSans.ttf')))
pdfmetrics.registerFont(TTFont('GuideBold',str(FONT/'DejaVuSans-Bold.ttf')))
pdfmetrics.registerFontFamily('Guide',normal='Guide',bold='GuideBold',italic='Guide',boldItalic='GuideBold')
BLUE=colors.HexColor('#16324F');TEAL=colors.HexColor('#087F8C');PALE=colors.HexColor('#EAF5F5');GRAY=colors.HexColor('#566574');LIGHT=colors.HexColor('#F0F3F7')
styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name='BodyGuide',fontName='Guide',fontSize=10.2,leading=15,spaceAfter=8,textColor=BLUE))
styles.add(ParagraphStyle(name='SmallGuide',fontName='Guide',fontSize=8.5,leading=12,spaceAfter=6,textColor=GRAY))
styles.add(ParagraphStyle(name='TitleGuide',fontName='GuideBold',fontSize=24,leading=29,spaceAfter=14,textColor=BLUE))
styles.add(ParagraphStyle(name='SectionGuide',fontName='GuideBold',fontSize=14,leading=19,spaceBefore=10,spaceAfter=8,textColor=TEAL))
styles.add(ParagraphStyle(name='CellGuide',fontName='Guide',fontSize=9.1,leading=12.5,textColor=BLUE))
styles.add(ParagraphStyle(name='WhiteGuide',fontName='GuideBold',fontSize=9.2,leading=13,textColor=colors.white))
styles.add(ParagraphStyle(name='KickerGuide',fontName='GuideBold',fontSize=9,leading=13,spaceAfter=9,textColor=TEAL))
W=A4[0]-40*mm
story=[]
def p(text,kind='BodyGuide'):return Paragraph(text,styles[kind])
def add(text,kind='BodyGuide'):story.append(p(text,kind))
def heading(text):add(text,'SectionGuide')
def title(n,text):
    add(f'GUIA DE LEITURA  /  {n:02d}','KickerGuide');add(text,'TitleGuide')
def box(text):
    t=Table([[p(text)]],colWidths=[W]);t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),PALE),('BOX',(0,0),(-1,-1),.5,TEAL),('LEFTPADDING',(0,0),(-1,-1),12),('RIGHTPADDING',(0,0),(-1,-1),12),('TOPPADDING',(0,0),(-1,-1),10),('BOTTOMPADDING',(0,0),(-1,-1),6)]));story.append(t);story.append(Spacer(1,9))
def table(headers,rows,widths):
    data=[[p(x,'WhiteGuide') for x in headers]]+[[p(str(x),'CellGuide') for x in row] for row in rows]
    t=Table(data,colWidths=widths,repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),BLUE),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,LIGHT]),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),8),('LINEBELOW',(0,0),(-1,0),.5,BLUE)]));story.append(t);story.append(Spacer(1,8))
def bullet(text):add('• '+text)
def page():story.append(PageBreak())

title(1,'O que fizemos<br/>e por que isso importa')
add('Resumo didático do artigo <b>Distribuição de Label-Flipping sob Dose Controlada: FedAvg e Mediana na MininetFed 2.0</b>.')
add('Matheus Teixeira de Aguiar | UFES | 30 de novembro de 2026','SmallGuide')
box('<b>Ideia central:</b> manter a mesma quantidade de rótulos errados e mudar sua distribuição entre clientes. Assim, investigamos o efeito de concentrar ou espalhar a corrupção, comparando duas formas de combinar os modelos.')
heading('Imagine oito escolas treinando juntas')
add('Cada escola tem suas próprias imagens de números escritos à mão. Todas treinam uma cópia de um modelo e enviam seus parâmetros a um servidor, que combina as contribuições. Algumas escolas maliciosas passam a ensinar que certas imagens do número <b>1</b> são <b>7</b>.')
add('Nossa pergunta é: <b>com a mesma quantidade total de exemplos adulterados, muda o resultado quando um cliente concentra o ataque ou quando vários dividem essa quantidade?</b>')
table(['8 clientes','42 execuções','1.050 rodadas'],[['Todos participam de cada rodada.','14 configurações, cada uma repetida três vezes.','Cada execução teve 25 rodadas.']],[W/3]*3)
heading('O caminho percorrido')
bullet('Preparamos MNIST oficial, partições disjuntas e testes limpos.')
bullet('Implementamos ataques e mediana, com auditoria da dose efetiva.')
bullet('Validamos o software, a rede e a bateria completa de experimentos.')
bullet('Comparamos os resultados com controles limpos e documentamos limites.')
add('Código, README, instalação, exemplos e evidências: <link href="https://github.com/matheustxaguiar/mininetfed-label-flipping" color="#087F8C">github.com/matheustxaguiar/mininetfed-label-flipping</link>.','SmallGuide')
page()

title(2,'Os conceitos, sem complicar')
table(['Conceito','O que significa no nosso estudo'],[
 ('Aprendizado federado','Treinar em vários clientes e combinar seus modelos. As imagens ficam nos clientes; o servidor recebe parâmetros.'),
 ('MNIST e modelo','MNIST contém imagens de dígitos de 0 a 9. A rede MLP aprende a atribuir uma dessas dez classes a cada imagem.'),
 ('Rodada e época','Época é uma passagem pelo treino local. Rodada inclui treino nos clientes, combinação no servidor e avaliação. Usamos uma época por rodada.'),
 ('Label-flipping','Trocar o rótulo de treino sem mudar a imagem. No ataque principal, uma imagem originalmente da classe 1 recebe o rótulo 7.'),
 ('IID e não-IID','IID aproxima distribuições semelhantes de classes nos clientes. Não-IID permite diferenças maiores, como um cliente ter principalmente certos dígitos. Avaliamos IID.'),
 ('Semente','Número que torna escolhas aleatórias repetíveis. Variamos sementes de treino e usamos um gerador separado para escolher os rótulos alterados.'),
 ('Controle limpo','Mesmo treinamento, mas sem corrupção. Ele mostra quais erros já ocorreriam sem ataque.')
],[120,W-120])
heading('FedAvg e mediana: duas maneiras de combinar')
add('<b>FedAvg</b> faz uma média dos parâmetros, ponderada pelo número de exemplos de cada cliente. <b>Mediana por coordenada</b> ordena os valores de cada parâmetro e usa o centro; para oito clientes, faz a média entre o 4º e o 5º valores.')
box('Exemplo com tamanhos iguais e uma coordenada fictícia: valores <b>1, 2, 3 e 100</b>. A média é <b>26,5</b>; a mediana é <b>2,5</b>. Isso ilustra resistência a um valor extremo, mas <b>não prova</b> proteção geral de um modelo treinado.')
add('Aprendizado federado não garante privacidade por si só. Mediana também não identifica automaticamente quem é o atacante.','SmallGuide')
page()

title(3,'Como desenhamos o experimento')
add('O cenário principal tem oito clientes, 60.000 imagens de treino e 10.000 de teste. O ataque é fixo: <b>1 → 7</b>. Os dados de teste e o arquivo original do dataset permanecem intactos.')
heading('Mesma dose, distribuições diferentes')
table(['Dose global','1 atacante','2 atacantes','3 atacantes'],[
 ('300 rótulos','300','150 por cliente','100 por cliente'),
 ('600 rótulos','600','300 por cliente','200 por cliente')
],[110,(W-110)/3,(W-110)/3,(W-110)/3])
add('Todos os clientes continuam treinando. “Três atacantes” não significa adicionar três novas identidades: são três dos oito participantes existentes. As imagens adulteradas são distintas, pois as partições não se sobrepõem.')
box('<b>O denominador importa.</b> A dose 600 é <b>1% dos 60.000 exemplos de treino</b>, mas <b>8,90% dos 6.742 exemplos da classe 1</b>. A fração alterada dentro de cada atacante depende de como a dose é distribuída.')
heading('Por que foram 42 execuções?')
add('<b>Com ataque:</b> 2 doses × 3 quantidades de atacantes × 2 agregadores × 3 repetições = <b>36</b>.<br/><b>Sem ataque:</b> 2 agregadores × 3 repetições = <b>6</b>.<br/><b>Total:</b> 42 execuções × 25 rodadas = <b>1.050 rodadas</b>.')
heading('O que ficou controlado')
bullet('Modelo, taxa de aprendizado, lotes, número de épocas e rodadas.')
bullet('Partição dos dados e orçamento global de corrupção em cada comparação.')
bullet('Controles e agregadores pareados por semente de treinamento.')
add('As três repetições combinam mudanças na semente e uma rotação previamente fixada da identidade adversária. Não são três partições independentes. A matriz principal usa só 1 → 7; colapso e troca aleatória foram validados funcionalmente, sem comparação científica de eficácia.','SmallGuide')
page()

title(4,'O que os resultados mostram')
table(['Cenário','Acurácia média','Diferença vs. limpo'],[
 ('FedAvg limpo','93,3200%','Referência'),
 ('FedAvg: dose 600 / 3 atacantes','93,2633%','-0,0567 p.p.'),
 ('Mediana limpa','93,3133%','Referência'),
 ('Mediana: dose 600 / 3 atacantes','93,2967%','-0,0167 p.p.')
],[W*.47,W*.25,W*.28])
add('<b>Acurácia</b> é a fração total de previsões corretas. <b>F1 macro</b> combina precisão e recall de cada classe e dá o mesmo peso às dez classes. A <b>taxa 1 → 7</b> mede quantos testes da classe 1 foram previstos como 7.')
box('A maior perda média foi <b>0,0567 ponto percentual</b>, aproximadamente <b>seis erros adicionais em 10.000 testes</b>, na média. Isso não significa uma queda de 5,67%.')
add('Em todas as execuções atacadas, houve <b>2 erros 1 → 7 entre 1.135 exemplos</b>: taxa de 0,1762%. O controle FedAvg já tinha um ou dois erros; o controle mediana tinha dois. Não podemos atribuir todos esses erros ao ataque.')
image=ROOT/'resultados/matriz-v1/efeito-dose.png'
if image.exists():story.append(Image(str(image),width=W,height=W*560/1440))
add('Figura: diferenças contra o controle pareado; barras mostram desvio-padrão amostral de três diferenças. O eixo usa centésimos de ponto percentual, não grandes perdas. Não são intervalos de confiança.','SmallGuide')
add('<b>Leitura correta:</b> o impacto foi pequeno nas condições testadas. Isso não prova equivalência dos agregadores, ausência de risco ou resistência a ataques mais fortes.')
page()

title(5,'Qual é a nossa contribuição?')
box('<b>Principal contribuição:</b> uma avaliação experimental rastreável de como a distribuição de uma dose fixa de corrupção entre clientes afeta FedAvg e mediana, acompanhada de código e auditoria dos exemplos alterados. O estudo caracteriza um regime no qual o ataque teve baixo impacto observado.')
heading('Como avançamos em relação à referência')
table(['Aspecto','Referência de Batista et al. (2024)','Nosso estudo'],[
 ('Foco','Ataque de colapso e estratégias de seleção/clusterização na MininetFed.','Distribuição de dose fixa entre clientes e comparação de agregação.'),
 ('Regra avaliada','0 vira 1; as demais classes viram 0.','Troca direcionada 1 → 7, com doses globais 300 e 600.'),
 ('Comparação','Desenho próprio do artigo de referência.','FedAvg e mediana com controles, três repetições e auditoria.'),
 ('Reprodução','Referência metodológica e bibliográfica.','Código, instruções, evidências, validação e análise offline publicados.')
],[W*.19,W*.40,W*.41])
add('A tabela compara desenhos, não acurácias entre versões. Modelos e configurações diferem; nossos números não demonstram que a ferramenta 2.0 seja superior à 1.0.','SmallGuide')
heading('Valor científico e publicação')
add('Temos experimento próprio, controles e conclusão apoiada nos dados. Um resultado de baixo impacto também informa quais condições <b>não produziram grande degradação observada</b>. Porém, ele não demonstra que label-flipping seja inofensivo.')
add('Não criamos um algoritmo de defesa novo nem descobrimos a ideia de coordenação entre atacantes. A literatura já trata desses temas. Nosso posicionamento é <b>replicação e extensão controlada</b>, com foco em rastreabilidade e na comparação definida.')
add('Publicação depende da relevância e originalidade exigidas pelo veículo e da avaliação dos revisores. O repositório público facilita a verificação; não garante aceitação. O próximo avanço precisa responder uma pergunta adicional, e não apenas aumentar a quantidade de execuções.')
page()

title(6,'Como tornar o trabalho mais forte')
add('<b>Propostas futuras - não executadas nesta matriz.</b> Preservamos o resultado atual. Qualquer extensão deve ter hipótese, condições e métricas definidas antes de começar.')
heading('1. Investigar dados não-IID')
add('Distribuir classes de forma mais desigual entre clientes permite testar se a heterogeneidade legítima dificulta a agregação e muda o efeito do ataque. Manter controles limpos e verificar se a dose cabe nos exemplos elegíveis de cada cliente. Exige implementar e validar um novo particionamento.')
heading('2. Ampliar repetições e separar fontes de variação')
add('Usar mais sementes e controlar separadamente identidade adversária e partição ajuda a avaliar estabilidade. Hoje, a rotação de identidade acompanha a semente. Mais repetições melhoram a descrição da variabilidade, mas não garantem significância nem criam relevância para uma diferença minúscula.')
heading('3. Planejar regimes de ameaça adicionais')
add('Uma dose mais alta, outro par de classes ou uma defesa específica, como FoolsGold, pode testar limites que a configuração atual não expõe. Cada mudança precisa de controles e de novas trajetórias de treinamento; não basta reagregar pesos antigos e afirmar o que outra defesa teria produzido.')
box('<b>Cuidado com a viabilidade da dose.</b> Com oito partições IID, cada cliente tem cerca de 842 ou 843 exemplos da classe 1. Não é possível concentrar, por exemplo, 3.000 trocas 1 → 7 em um único cliente desse desenho. Para aumentar muito a corrupção, seria necessário reformular o cenário e declarar a nova pergunta.')
heading('Uma explicação de 30 segundos')
add('“Treinamos oito clientes com MNIST e alteramos uma quantidade fixa de rótulos, concentrada em um ou distribuída entre vários. Comparamos FedAvg e mediana em 42 execuções. O ataque teve pouco efeito nesse regime, e não estabelecemos superioridade uniforme da mediana. Entregamos código e auditoria para reproduzir e ampliar a análise.”')
add('Fonte: artigo atualizado e evidências em resultados/matriz-v1. Conceitos e antecedentes: McMahan et al. (2017), Yin et al. (2018), Batista et al. (2024) e Fung et al. (2020), com referências completas no artigo. Este guia explica o estudo e suas possibilidades de continuidade; não substitui o manuscrito científico.','SmallGuide')

def footer(canvas,doc):
    canvas.saveState();canvas.setStrokeColor(TEAL);canvas.setLineWidth(.8);canvas.line(20*mm,A4[1]-13*mm,A4[0]-20*mm,A4[1]-13*mm)
    canvas.setFont('Guide',8);canvas.setFillColor(GRAY);canvas.drawString(20*mm,12*mm,'MATHEUS TEIXEIRA DE AGUIAR  |  UFES  |  30/11/2026')
    canvas.drawRightString(A4[0]-20*mm,12*mm,str(doc.page));canvas.restoreState()
OUT.parent.mkdir(exist_ok=True)
doc=SimpleDocTemplate(str(OUT),pagesize=A4,rightMargin=20*mm,leftMargin=20*mm,topMargin=21*mm,bottomMargin=21*mm,title='Resumo didático - Label-Flipping na MininetFed 2.0',author='Matheus Teixeira de Aguiar')
doc.build(story,onFirstPage=footer,onLaterPages=footer)
print(OUT)
