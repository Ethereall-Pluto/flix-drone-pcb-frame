import json, sys
from sexp import parse, find, first
n = parse(open(sys.argv[1]).read())[0]
comps = [[first(c,'ref')[1], first(c,'value')[1], first(c,'footprint')[1]] for c in find(first(n,'components'),'comp')]
pads = {}
for net in find(first(n,'nets'),'net'):
    name = first(net,'name')[1]
    for node in find(net,'node'):
        pads[first(node,'ref')[1]+'.'+first(node,'pin')[1]] = name
json.dump({'comps':comps,'pads':pads}, open(sys.argv[2],'w'), indent=1)
