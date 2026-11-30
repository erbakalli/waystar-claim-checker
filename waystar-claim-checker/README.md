## Agency-independent GUI

Agency selection has been removed. The application accepts workbooks from any
agency; Office is taken from each input row's Office, Agency, Agency Name or
Office Name column and stays blank if it is unavailable.

Payer selection has also been removed. The app detects a visible Claims search
on either supported integration. Open the Claims portal you want to check before
starting. When more than one candidate is visible, it stops instead of guessing.
Choose the worksheet when prompted if more than one Medicare/NGS sheet matches.
Office and Payor values are read from input identity columns or explicit portal
labels; conflicting values are flagged for review before searching. A payer
is never inferred from the portal hostname. A new browser starts at the Waystar login page; navigate inside Waystar to the Claims portal you need.

# Waystar Claim Checker

Programi perdor vetem automatizimin live te Waystar.

## Input nga Collection Transformer v4.0.0

Zgjidh direkt Excel-in e transformuar (.xlsx); nuk ka nevoje te riemertosh kolonat.
Jane verifikuar output-et e ZIP-it Collection Transformer v4.0.0 (1): KanTime
Receivables Aging, KanTime Invoice (Invoice No. / Statement Period), AlayaCare
dhe HHAeXchange me emra kolonash te bashkuar ose me hapesira. Nese kerkohet,
zgjidh worksheet-in qe permban te dhenat e transformuara.

Kerkimi vazhdon te perdore Invoice No / Invoice Number / InvoiceNumber / Invoice #.
ID_for_Portal, emrat Client First Name / Client Last Name dhe Payer Source njihen.
Per Not Found, Statement Period ndahet ne datat reale te sherbimit; StartDate dhe
EndDate qe CT shton si dritare DOS +/- 7 dite nuk paraqiten si periudhe sherbimi.
Recheck = No anashkalohet dhe Last Action Taken ruhet ne raport.
Input-i i transformuar, kolonat e tij, formulat dhe formatimi nuk ndryshohen.
Rezultati mbetet raport me Claims dhe Summary; te dhenat e gjetura ne portal
kane perparesi ndaj fallback-ut nga input-i. Testet perdorin vetem te dhena sintetike.

Nderfaqja ndjek paraqitjen e Cigna Claim Checker: kater butonat kryesore ne nje
rresht, progres me perqindje dhe numerim, Open Logs dhe New run. New run
pastron zgjedhjen e input-it dhe ekranin e progresit; menyra e browser-it dhe
sesioni i login-it ruhen. Separate automation window dhe Use my open Edge
mbeten te disponueshme te Settings (ikona e cilesimeve). Ikona e cilesimeve prane New run hap opsionet e browser-it. Open Output Folder eshte hequr.

## Nisja

Hap Run Claims.cmd. Ai nis dist/Waystar Claim Checker.exe.
Nuk kerkohet Python per executable-in. Microsoft Edge duhet te jete i instaluar.
Te Settings (ikona e cilesimeve) zgjidh njeren nga dy menyrat:
- Separate automation window (zgjedhja fillestare): hap Edge te programit dhe kryen login ne Waystar.
- Use my open Edge: lidhet me Edge ku punon zakonisht dhe perdor sesionin ekzistues.
  Ne ate Edge hap edge://inspect/#remote-debugging dhe aktivizo
  Allow remote debugging for this browser instance. Mbaje Edge hapur.
  Kur klikon Open Browser, prano lidhjen nese Edge shfaq kerkesen.
  Mjafton nje klikim: tab-i shfaqet menjehere dhe programi pret search-in ose login-in.
  Kur SSO vonohet, programi riprovon vete ne te njejtin tab; nuk nevojiten klikime te perseritura.
  Lidhja ekzistuese ruhet dhe nje tab login-i Waystar i hapur perdoret perseri.
  Nese lidhja nuk eshte aktivizuar, programi tregon udhezimin pa hapur profil tjeter.
  Mbyllja e programit le Edge dhe tab-et e punes hapur.

1. Zgjidh workbook-un te Receivables Excel.
   Sheeti zbulohet nga emri (NGS ose Medicare); kur ka disa perputhje, zgjidhet manualisht.
   NGS njeh p.sh. NGS, ngs, NGS Payer; HH - Medicare njeh Medicare, HH,
   Home Health dhe kombinime si Medicare Home Health, pavaresisht shkronjave dhe ndareseve.
   Kur nuk ka perputhje ose ka disa, programi kerkon zgjedhjen manuale te sheet-it.
   Cancel ndalon pergatitjen pa nisur kerkimin e claim-eve.
   Vetem Invoice No / Invoice Number / InvoiceNumber eshte kolone e detyrueshme.
   Insurance ID, datat, Invoice Amount dhe Comments jane opsionale; kerkimi perdor PCN.
   Ne rezultatet e portalit, Beneficiary ID, DCN dhe Claim Status mund te jene bosh.
   Rreshtat pranohen kur PCN perputhet me kerkimin; fushat qe mungojne mbeten bosh ne output.
2. Kliko Open Browser: hap https://login.zirmed.com/ui dhe kryej login/MFA ne Waystar.
   Pas login-it, kerkimi NGS perdor integrimin tabappid=87 (claimseditor.ecorpnet.com).
   Kerkimi HH - Medicare perdor integrimin tabappid=85 (analytics.ecorpnet.com).
   Portali zbulohet nga faqja Claims e hapur; Office merret nga input-i ose Account i portalit, duke shenuar konfliktet per kontroll.
   Kjo lidhje nuk ndryshon automatikisht Account-in ne Waystar.
   Open Browser punon edhe pa Excel te zgjedhur; perdor tab-in Waystar te hapur
   ose hap nje tab te ri ne Edge ekzistues. Tab-et e tjera nuk ndryshohen.
   Excel-i pergatitet kur klikon Start Automation dhe login-i ruhet kur ndryshon raporti.
3. Kliko Start Automation. End Automation ndalon ne menyre te sigurt.

Programi kerkon Invoice No ne menyren PCN dhe lexon te gjitha claim-et e kthyera.
Kerkimet e njepasnjeshme perdorin search-in lart ne te njejten faqe rezultatesh.
Nisja perdor faqen Claims ekzistuese kur search-i eshte gati, edhe kur ndryshon raporti.
Faqja e integrimit rihapet vetem kur search-i mungon ose duhet rikuperim.
Log-u tregon pergatitjen e search-it, leximin e Account dhe nisjen e faturave.
Programi pret ndryshimin e rezultateve perpara leximit; rezultatet e vjetra nuk pranohen.
Kur kerkimi hap nje dokument te ri, rezultatet lexohen pasi dokumenti eshte parsuar
dhe pergjigjja HTTP eshte e suksesshme, edhe kur njoftimi requestfinished vonohet.
Rezultatet duhet te jene te qendrueshme perpara leximit. Gabimet e leximit riprovohen deri ne 3 here.
Nese nje fature nuk lexohet, mbetet Retry later dhe gabimi shfaqet te LastError;
programi vazhdon me faturat e tjera. Probleme te perseritura te sesionit mund te kerkojne ndalim ose login.
Nuk ndryshon apo dergon claim-e ne portal.
Raporti ruhet prane Excel-it ne <source name> - Waystar Claims Output.
Nese raporti eshte i hapur ne Excel, ruhet nje kopje e re me Updated ne emer.
Programi shfaq path-in e sakte te raportit te ri ne log-un e dritares.
Claims ka 34 kolona sipas modelit, nje rresht per fature dhe claim-e te numertuara brenda qelizave.
Fushat pa te dhena mbeten bosh. Excel-i origjinal dhe Comments ruhen.
Office lexohet nga emri prane Account ne fillim (pa numrin e llogarise)
dhe vendoset njesoj vetem ne rreshtat e perpunuar, edhe kur nuk gjenden claim-e.
Contract merr payer-in e zgjedhur vetem ne rreshtat e perpunuar te Claims.
Office dhe Contract mbeten bosh ne rreshtat ende ne pritje dhe plotesohen kur perpunohen.
Claims ka vija ndarese te holla gri rreth cdo qelize, perfshire qelizat bosh.
Kur portali tregon Suspense, Claim Status dhe Pay. Status ne output shfaqin PENDING. AutomationStatus tregon gjendjen e automatizimit.
VisitDate tregon periudhen Stmt Start - Stmt End ne formatin MM/DD/YYYY - MM/DD/YYYY.
Visit/Supply/Expense merr Total Charges nga Waystar.
InvoiceNumber merr PCN nga portali kur gjenden claim-e.
Kur kerkimi kthen Not Found, Claims shfaq te dhenat e pacientit dhe fatures nga input-i:
emrin, Invoice No, Insurance ID / Patient ID, DOB, datat, shumen, balancen dhe shenimet qe jane te pranishme.
Claim Status, Pay. Status dhe AutomationStatus tregojne Not Found.
Note(s)/ Follow Up sqaron qe keto te dhena vijne nga input-i; fatura nuk numerohet si claim i gjetur.
Fushat e pageses dhe identifikimit te claim-it nga portali mbeten bosh.
Invoice Date merr Received Date / Original Rec Date nga portali; kur mungon, perdor Invoice Date nga input-i.
DOB merret nga DOB / Date of Birth / Birth Date ne input, edhe per claim-et e perfunduara.
Eksporti ploteson edhe datat bosh ne rezultatet e ruajtura, pa rikerkuar claim-et.
Amount merr Total Charges.
PaidAmount dhe Paid Amount marrin Provider Reimb; mungesa e shumes mbetet bosh.
Adj. dhe Balance jane Total Charges - Provider Reimb; kur mungon nje shume mbeten bosh.
Pay. Status merr Claim Status dhe TRN merr DCN nga portali, duke ruajtur zerot ne fillim.
AltPatientID merr Beneficiary ID; StartDate dhe EndDate marrin Stmt Start dhe Stmt End.
Claim ID merr DCN; Billed Amount merr Total Charges dhe Claim Status merr statusin e portalit.
Denial Reason merr pershkrimin e Primary Reason, jo kodin numerik.
Primary Reason is detected per cell for all three payors, independent of agency
or payer labels. Explicit reason.aspx links open a popup; other cells use a
valid descriptive title or fresh hover tooltip. If hovering exposes no tooltip,
a generic code link, button or clickable cell is tried. The popup must contain
the matching reason code and a valid description, then close before continuing.
Previously loaded iframe documents cannot supply the next claim's description.
Missing or ambiguous targets, mismatched codes and broken popups fail the invoice
rather than exporting unverified data. No manual payer selection is required.
Per cdo Invoice No lexohen te gjitha rreshtat e kthyer dhe faqet pasuese te grid-it,
pastaj kerkohet fatura tjeter. Log-u tregon pritjen e kerkimit dhe Primary Reason per cdo claim.
Nese nje faqe ose reason nuk lexohet, fatura nuk ruhet si e perfunduar me rezultate te pjesshme.
Finalized Date merr Paid Date nga portali; pa Paid Date mbetet bosh.

## Resume nga Excel

`AutomationStatus` dhe `LastError` perdoren per vazhdimin e automatizimit;
statusi i claim-it mbahet te `Claim Status` (`Suspense` eksportohet si `PENDING`).

- `Done`: kontrolli perfundoi, perfshire `Not Found`; rreshti nuk rikerkohet.
- `Skipped`: rreshti eshte anashkaluar; nuk rikerkohet.
- `Retry later`, `Pending`, `In Progress`, status bosh ose i panjohur: rreshti kontrollohet perseri.
- `LastError` me tekst: rreshti riprovohet edhe nese `AutomationStatus` eshte `Done` ose `Skipped`.
  Pas nje kontrolli te suksesshem, `LastError` pastrohet.

Per te vazhduar ne te njejtin kompjuter, zgjidh input-in e pandryshuar dhe prano
`Resume saved run` kur shfaqet. Progresi ruhet pas cdo fature.
Mund te zgjedhesh edhe raportin e daljes si `Receivables Excel`: programi lexon
kolonat nga fleta `Claims` (zgjidhe manualisht kur kerkohet), ruan rezultatet e perfunduara dhe kontrollon
vetem rreshtat e mbetur. Kjo funksionon edhe pa databazen lokale te ekzekutimit te pare.
Per te rikerkuar nje rresht nga raporti, pastro `AutomationStatus` ose vendos `Retry later`.
Input-i nuk ndryshohet; programi gjeneron nje raport te ri.

Raportet e vjetra me `AutomationStatus = Pending` ose `Not Found` trajtohen si
te paperfunduara dhe rikontrollohen; vetem statuset teknike `Done` / `Skipped`
pa `LastError` lejojne anashkalimin.

## Skedaret

- dist: executable-i live, portal-profile.json dhe udhezimet e perdorimit.
- src dhe main.py: kodi i automatizimit live.
- portal-profile.json: konfigurimi aktiv i Waystar; duhet prane executable-it.
- ../Kantime-engine-main/src: engine-i lokal i perdorur nga programi.
- .venv: varesite per nisjen nga Python dhe rindertim.
- tests: kontrollet e kerkimit live, eksportit dhe ruajtjes se te dhenave.
- .kantime-build: vetem burimet Tcl/Tk te nevojshme per rindertim.
- Waystar Claim Checker.spec, pyproject.toml, kantime.toml: konfigurimi i build-it.

## Mirembajtja

Nga kjo dosje:

    .\.venv\Scripts\python.exe main.py --smoke-test
    .\.venv\Scripts\python.exe -m unittest discover -s tests -v
    .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean "Waystar Claim Checker.spec"

Pas rindertimit, kopjo portal-profile.json ne dist.
Kontrollet automatike perdorin te dhena testimi; verifikimi ne portal kerkon login-in tend.
Per nje prove reale fillestare, vendos Claims per batch ne 1.

## Master-standard alignment (Waystar)

See the repository README's master-standard interpretation. Standard output
columns in the generated Claims sheet use the same blue headers,
per-column minimum widths and multiline alignment. Claims columns adapt to their
content, with wider description columns and row heights sized for long reasons.
Recheck dropdowns are applied to generated review sheets.
Input aliases are shared with the Not Found fallback, including Client Name,
Invoice #, Total Billed, Billed, Member ID, Client ID and DOS. Real Waystar reasons
remain in Denial Reason for fully paid claims. Existing input column positions,
LAT/Recheck values and formulas remain preserved in the input file. The exported
workbook contains only Claims and Summary, opens on Claims, and excludes source
worksheets and the internal Results sheet.

## Office and Payor detection

Office and Payor are read from source columns and explicit portal identity labels.
NGS, Palmetto GBA and HH Medicare are the three payor labels; MD Home Health is an
Office. Missing values fall back to the portal Account/Payer information. Conflicts
are marked Identity Review and the invoice is left for retry without searching.
Original source identity is preserved; the Claims sheet shows resolved Payor.
If portal identity cannot be read, the output warns rather than fabricating it.
