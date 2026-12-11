import json,sys,re,copy
R='/home/claude/tkre-tony/dashboard/assets/'
of=json.load(open(R+'office_cards.json')); bc=json.load(open(R+'building_cards.json')); so=json.load(open(R+'single_owner.json'))
def slug(n):
    n=n.lower().replace('&',' and ').replace("'",'').replace('’','')
    return re.sub(r'^-+|-+$','',re.sub(r'[^a-z0-9]+','-',n))[:80]
MTD_WS='https://www.mingtiandi.com/real-estate/retail/frasers-centrepoint-trust-selling-singapores-white-sands-mall/'
MTD_RV='https://www.mingtiandi.com/real-estate/retail/sc-capital-selling-singapore-mall-for-20-above-2019-price/'
MTD_OH='https://www.mingtiandi.com/real-estate/finance/singapore-investor-westmont-buy-tanjong-pagar-hotel-for-211m/'
WIKI_HM='https://en.wikipedia.org/wiki/Heartland_Mall'
# name, kind, submarket, address, postal, lat, lng, owner, aliases, land
B=[
 ("Junction 10","Retail","Bukit Panjang","1 Woodlands Road, Singapore 677899","677899",1.380182,103.760419,None,["Junction 10 Mall","DBS Junction 10"],"Private lot MK11-03636K (edge strips on HDB lot MK11-04092A and lot MK11-03918N)"),
 ("Djit Sun Mall","Retail","Ang Mo Kio","5 Ang Mo Kio Central 2, Singapore 569663","569663",1.372854,103.847608,None,["Djitsun Mall","Djitsun"],"HDB lot MK18-07865X"),
 ("Broadway Plaza","Retail","Ang Mo Kio","4190 Ang Mo Kio Avenue 6, Singapore 569841","569841",1.371936,103.845974,None,[],None),
 ("Leisure Park Kallang","Retail","Kallang","5 Stadium Walk, Singapore 397693","397693",1.302222,103.876153,
   ["Jack Investment Pte Ltd",None,"Disclosed","Owner, per press reports. The same group (Han Chee Juan) bought Swing By @ Thomson in Apr 2026 and, through Growth Capital, White Sands in Sep 2026.",MTD_WS],
   ["Kallang Leisure Park","DBS Kallang Leisure Park","Leisure Drome"],"Private lot MK25-02732X"),
 ("Changi Exhibition Centre","Exhibition venue","Changi","9 Aviation Park Road, Singapore 498760","498760",1.363941,104.022179,
   ["Civil Aviation Authority of Singapore (CAAS)",None,"Inferred","Holder of the land lot (MK31-04514X) on URA Space. The venue operator is not recorded here.",None],
   ["CEC","Singapore Airshow venue"],"CAAS lot MK31-04514X"),
 ("Heartland Mall Kovan","Retail","Hougang","205 Hougang Street 21, Singapore 530205","530205",1.359542,103.885167,
   ["Master Contract Services",None,"Disclosed","Owns the lower three levels, bought from Keppel's Alpha Investment Partners in 2016. A buyer linked to the group took Rivervale Mall in Sep 2026, and its co-owner Leow Ban Leong led the Orchid Hotel purchase in Jun 2026.",WIKI_HM],
   ["Heartland Mall","Citibank Heartland Mall"],"HDB lot MK22-07188C"),
 ("Grantral Mall @ Clementi","Retail","Clementi","3151 Commonwealth Avenue West, Singapore 129581","129581",1.314231,103.765098,None,["Grantral Mall","Grantral Mall Clementi"],"HDB lot MK05-03466W"),
 ("600 @ Toa Payoh","Retail","Toa Payoh","600 Lorong 4 Toa Payoh, Singapore 319515","319515",1.334042,103.850955,None,["600 Toa Payoh","600@Toa Payoh"],"HDB lot MK17-03400V"),
 ("Jelita Mall","Retail","Holland Road","293 Holland Road, Singapore 278628","278628",1.317562,103.785841,None,["Cold Storage Jelita","Jelita Shopping Centre","Jelita"],"Private lots MK04-04017L and MK04-04019M"),
 ("The Punggol Settlement","Retail · F&B","Punggol Point","500 New Punggol Road, Singapore 828617","828617",1.42050,103.91210,None,["Punggol Settlement"],"HDB lots MK21-03248X and MK21-03418P; private lot MK21-01917V"),
 ("321 Clementi","Retail","Clementi","321 Clementi Avenue 3, Singapore 129905","129905",1.312025,103.764961,None,["321 Clementi Mall"],"HDB lots MK05-03398A, MK05-08733V, MK05-09095C and MK05-09097W"),
 ("Equinix SG1","Data centre","Ayer Rajah","20 Ayer Rajah Crescent, Singapore 139964","139964",1.2951,103.789763,
   ["Equinix",None,"Inferred","Data centre operator. The land lot (MK03-05365X) is JTC land on URA Space; the building's owner is not confirmed here.",None],
   ["Equinix Singapore SG1","SG1 data centre","20 Ayer Rajah Crescent"],"JTC lot MK03-05365X"),
 ("Global Switch Woodlands","Data centre","Woodlands","7 Woodlands Height, Singapore 737858","737858",1.429166,103.798406,
   ["Global Switch",None,"Inferred","Data centre operator. The land lot (MK13-05685A) is JTC land on URA Space.",None],
   ["Global Switch Singapore Woodlands","7 Woodlands Height"],"JTC lot MK13-05685A"),
 ("ST Engineering Hub","Business park","Ang Mo Kio","1 Ang Mo Kio Electronics Park Road, Singapore 567710","567710",1.389856,103.8477,
   ["ST Engineering",None,"Inferred","Own-use corporate campus. The land lots are JTC land on URA Space.",None],
   ["STE Hub","ST Engineering campus"],"JTC lots MK18-17995T, MK18-18261L, MK18-18262C and MK18-18263M"),
 ("Global Switch Tai Seng","Data centre","Tai Seng","2 Tai Seng Avenue, Singapore 534408","534408",1.336708,103.893935,
   ["Global Switch",None,"Inferred","Data centre operator.",None],
   ["Global Switch Singapore Tai Seng","2 Tai Seng Avenue"],None),
]
have={r[0] for r in of['rows']}
for b in B:
    assert b[0] not in have, b[0]
    ow=(b[7][:4]+[None]) if b[7] else None   # url goes to the card's sources, not the 'owner website' slot
    of['rows'].append([b[0],b[2],b[3],[b[4]],b[5],b[6],ow,b[8],None,None,b[1]])
    k=slug(b[0]); assert k not in bc['buildings'], k
    facts=[]
    if b[9]: facts.append(["Land lots (URA Space)",b[9]])
    src=[{"t":"URA Space land lots, checked by PropertyAtlas, 11 Dec 2026"}]
    if b[7] and b[7][4]: src.append({"t":{MTD_WS:"Mingtiandi, White Sands sale to Growth Capital (Jack Investment), Jul 2026",WIKI_HM:"Heartland Mall, Wikipedia (ownership history, citing The Business Times)"}[b[7][4]],"u":b[7][4]})
    rec={"name":b[0],"aliases":[b[0]]+b[8],"postal":b[4]}
    if facts: rec["facts"]=facts
    rec["sources"]=src; rec["reviewed"]="2026-12-11"
    bc['buildings'][k]=rec
of['shape']=of['shape'][:10]+['kind (default Office)']
of['source']=of['source'].replace('Corporate Locations guide with no caveat, Green Mark or REIT record.','Corporate Locations guide with no caveat, Green Mark or REIT record; from S480 also malls, data centres and other buildings with no caveat (gap batch 1).')
of['built']='2026-12-11'
# Rivervale Mall + Orchid Hotel (caveat pins)
bc['buildings']['rivervale-mall']={"name":"Rivervale Mall","aliases":["RIVERVALE MALL","Rivervale Mall"],"chips":["Whole building","99 yrs from 06/12/1997","NLA ~81,100 sq ft"],
 "owners":[{"n":"Buyer linked to Master Contract Services","basis":"Inferred","d":"Bought in Sep 2026 through a share deal, so no caveat was lodged. The buyer is unnamed; press reports link it to Master Contract Services, whose co-owner Leow Ban Leong led the Orchid Hotel purchase in Jun 2026."}],
 "events":[
  {"y":"SEP 2026 · SALE","tag":"Off-market","kind":"deal","t":"Sold by SC Capital Partners (SC Core Fund)","m":[["S$276.0m","price"],["~S$3,400","psf NLA (81,100 sq ft)"],["+20%","vs 2019 price","up"]],"d":"Share deal, completed 30 Sep 2026; no caveat lodged. About 6% above the Jun 2026 valuation. Broker: Savills."},
  {"y":"MAR 2019 · SALE","kind":"deal","t":"Bought by SC Capital Partners from an AEW fund","m":[["S$230.0m","price"],["S$2,833","psf NLA"]],"d":"Bought via the company that holds the mall."},
  {"y":"OCT 2015 · SALE","kind":"deal","t":"Bought by AEW from CapitaLand Mall Trust","m":[["S$190.5m","price"]]}],
 "facts":[["Net lettable area","About 81,100 sq ft over three storeys, with a four-storey car park"]],
 "sources":[{"t":"Mingtiandi, SC Capital selling Rivervale Mall, 21 Sep 2026","u":MTD_RV},{"t":"IREI, SC Capital Partners sells Rivervale Mall for S$276m, 30 Sep 2026","u":"https://irei.com/news/sc-capital-partners-sells-rivervale-mall-in-singapore-for-s230m/"},{"t":"The Business Times (via Lush Home), AEW sells Rivervale Mall for S$230m, Mar 2019","u":"https://www.lushhomemedia.com/?p=69888"}],
 "reviewed":"2026-12-11"}
bc['buildings']['orchid-hotel']={"name":"Orchid Hotel","aliases":["ORCHID HOTEL","Orchid Hotel","1 Tras Link"],
 "events":[{"y":"JUN 2026 · HOTEL SALE","tag":"Off-market","kind":"deal","t":"Hotel component sold to a Leow Ban Leong-led venture with Westmont","m":[["S$273.0m","price"],["272","keys"],["~S$1.0m","per key"]],
   "d":"Covers the hotel on levels 3 to 20 and a 5,000 sq ft strata office unit on level 2. Seller Orchid Hotel Pte Ltd (family of the late Chng Gim Huat, CGH Group). Westmont Hospitality Group holds the minority stake and is expected to asset-manage. Other strata units in the building trade separately (listed below)."}],
 "facts":[["Building","20 storeys; site won at a state tender in 2007. The hotel takes levels 3 to 20"]],
 "sources":[{"t":"Mingtiandi, Leow Ban Leong and Westmont buy Orchid Hotel, 20 Jun 2026","u":MTD_OH},{"t":"IREI, Singapore hotel sells for $211m, 22 Jun 2026","u":"https://irei.com/news/singapore-hotel-sells-for-211m/"}],
 "reviewed":"2026-12-11"}
# White Sands
n=0
for r in so['rows']:
    if r[0]=='White Sands':
        assert 'Growth Capital Pte Ltd' in r[13] and 'Jack Investment' not in r[13]
        r[13]=r[13].replace('Growth Capital Pte Ltd','Growth Capital Pte Ltd (Jack Investment group)'); n+=1
assert n==1
json.dump(of,open('out/office_cards.json','w'),ensure_ascii=False,separators=(',',':'))
json.dump(bc,open('out/building_cards.json','w'),ensure_ascii=False,indent=1)
json.dump(so,open('out/single_owner.json','w'),ensure_ascii=False,separators=(',',':'))
print('ok',len(of['rows']),len(bc['buildings']))
