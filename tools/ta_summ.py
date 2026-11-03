import json,sys,re
for f in sys.argv[1:]:
    t=open(f).read(); t=t[t.index('{'):t.rindex('}')+1]; d=json.loads(t)["data"]
    items=(d.get("shorts") or [])+(d.get("videos") or [])
    print("==",f, d.get("billing",""), len(items))
    for x in sorted(items,key=lambda x:-(x.get("view_count_int") or 0))[:10]:
        print(f'{x.get("view_count_int") or 0:>11,} | {x.get("publish_date_text","")[:14]:14} | {x.get("channel",{}).get("handle") or x.get("channel",{}).get("title")} | {x["title"][:80]} | {x["id"]}')
