#!/usr/bin/env python3
"""Faithfully export the final Mermaid source to PNG/SVG with existing matplotlib.
No dependency download and no database access.
"""
import re, math, shutil, subprocess
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib import rcParams
rcParams.update({'font.family':'DejaVu Sans','svg.fonttype':'none'})
ROOT=Path.cwd(); src=ROOT/'docs/uml/07_final_models_and_week4_sequences.md'; dest=ROOT/'docs/uml/final';dest.mkdir(parents=True,exist_ok=True)
blocks=re.findall(r'```mermaid\s*\n(.*?)\n```',src.read_text(),re.S)
assert len(blocks)>=4 and blocks[0].startswith('classDiagram'), 'Unexpected final UML source'
classes={m.group(1):[l.strip() for l in m.group(2).splitlines() if l.strip()] for m in re.finditer(r'^class (\w+) \{\n(.*?)^\}',blocks[0],re.M|re.S)}
assert len(classes)==12, 'Expected twelve current domain classes'
for m in re.finditer(r'^class (\w+)\s*$',blocks[0],re.M):classes.setdefault(m.group(1),[])
rels=re.findall(r'^(\w+) "([^"]+)" -- "([^"]+)" (\w+) : (\w+)\s*$',blocks[0],re.M)
assert len(rels)==16 and all(a in classes and b in classes for a,_,_,b,_ in rels), 'Unexpected relations'
COL='#075e52'; INK='#193e38'; LIGHT='#edf8f3'; EDGE='#7faca3'
def save(fig,name):
    for ext in ('png','svg'):fig.savefig(dest/(name+'.'+ext),dpi=145,bbox_inches='tight',facecolor='white')
    plt.close(fig)
def box(ax,x,y,w,h,fill=LIGHT,line=EDGE,r=.06):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle=f'round,pad=0.025,rounding_size={r}',facecolor=fill,edgecolor=line,linewidth=1.1,zorder=3))
# Graphviz is preferred when available, but matplotlib fallback has no system dependency.
dot=shutil.which('dot')
if dot:
    import html
    statements=['digraph UML {','graph [rankdir=LR, bgcolor="white", splines=polyline, nodesep=0.5, ranksep=1];','node [shape=plain, fontname="DejaVu Sans"];','edge [fontname="DejaVu Sans", fontsize=9, color="#4c756e", dir=none];']
    for name,fields in classes.items():
        table='<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="6" COLOR="#7faca3"><TR><TD BGCOLOR="#087b67"><FONT COLOR="white"><B>'+name+'</B></FONT></TD></TR>'
        table+=''.join('<TR><TD ALIGN="LEFT">'+html.escape(field)+'</TD></TR>' for field in fields);table+='</TABLE>'
        statements.append(f'{name} [label=<{table}>];')
    for a,l,r,b,f in rels:statements.append(f'{a} -> {b} [label="{f}", taillabel="{l}", headlabel="{r}"];')
    statements.append('}')
    source=dest/'01_class_diagram.dot';source.write_text('\n'.join(statements)+'\n')
    for ext in ('png','svg'):subprocess.run([dot,'-T'+ext,str(source),'-o',str(dest/('01_class_diagram.'+ext))],check=True)
else:
    # The visual index retains all class fields and every exact association/cardinality.
    # The separate relation diagram below is the compact connected overview.
    names=list(classes); cols=3; rows=math.ceil(len(names)/cols)
    groups=[names[i:i+cols] for i in range(0,len(names),cols)]
    heights=[max(0.9,max(len(classes[n]) for n in g)*0.21+0.65) for g in groups]
    total=sum(heights)+rows*.35+0.9
    fig,ax=plt.subplots(figsize=(17,total*0.95)); ax.set_xlim(0,15);ax.set_ylim(0,total);ax.axis('off')
    ax.text(.15,total-.2,'PharmaSovereign-TN | UML final — classes et attributs',fontsize=20,color=COL,weight='bold',va='top')
    y=total-.85
    for g,h in zip(groups,heights):
        for i,name in enumerate(g):
            x=.15+i*5; hh=max(.72,len(classes[name])*.21+.65); bottom=y-hh
            box(ax,x,bottom,4.68,hh); ax.add_patch(FancyBboxPatch((x,bottom+hh-.43),4.68,.43,boxstyle='round,pad=.015,rounding_size=.04',facecolor=COL,edgecolor=COL,zorder=4))
            ax.text(x+.12,bottom+hh-.215,name,fontsize=10.5,color='white',weight='bold',va='center',zorder=5)
            for j,field in enumerate(classes[name]):ax.text(x+.14,bottom+hh-.58-j*.21,field,fontsize=8.3,color=INK,va='top',zorder=5)
        y-=h+.35
    save(fig,'01_class_diagram')
# Exact association inventory and connected overview. Relations numbered to avoid label overlap.
order=[n for n in ['Group','Permission','StakeholderUser','PharmacyNode','MedicineInventorySnapshot','MedicineBatch','ColdChainReading','CustodyTransfer','AnomalyAndForecastEvent','AgentLoopExecution','CustodyAnchorRequest','CustodyAnchorAuditEvent','OnChainZKReceipt','PharmaNotification'] if n in classes]
order+= [n for n in classes if n not in order]
fig,ax=plt.subplots(figsize=(18,10.8));ax.axis('off');ax.set_xlim(0,18);ax.set_ylim(0,10.8)
ax.text(.1,10.6,'PharmaSovereign-TN | UML final — associations et multiplicités',fontsize=19,color=COL,weight='bold',va='top')
# Arrange the graph in three columns; the indexed list is authoritative for exact field and cardinality.
coords={n:(.15+3.25*(i%3),9.25-1.75*(i//3)) for i,n in enumerate(order)}
for i,(a,l,r,b,f) in enumerate(rels,1):
    xa,ya=coords[a];xb,yb=coords[b];
    ax.plot([xa+1.48,xb+1.48],[ya+.34,yb+.34],color='#8aa8a1',lw=1.3,zorder=1,alpha=.9)
    ax.text((xa+xb)/2+1.48,(ya+yb)/2+.34+(.12 if i%2 else -.12),str(i),fontsize=8,color=INK,ha='center',va='center',bbox={'boxstyle':'circle,pad=.16','fc':'white','ec':EDGE},zorder=2)
for n,(x,y) in coords.items():
    box(ax,x,y,2.96,.68);ax.text(x+1.48,y+.34,n,fontsize=8.5,color=COL,weight='bold',ha='center',va='center',zorder=5)
ax.text(10.05,9.9,'Relations de la source Mermaid',fontsize=13,color=COL,weight='bold')
for i,(a,l,r,b,f) in enumerate(rels,1):
    y=9.45-(i-1)*.52
    ax.text(10.05,y,f'{i:02d}  {a} [{l}] — [{r}] {b}',fontsize=8.5,color=INK,weight='bold',va='top')
    ax.text(10.38,y-.23,f'Champ : {f}',fontsize=8,color='#51746c',va='top')
save(fig,'02_class_relations')
for idx,block in enumerate(blocks[1:],1):
    assert block.startswith('sequenceDiagram'),'Unsupported Mermaid block'
    participants=dict(re.findall(r'^\s*participant (\w+) as (.+)$',block,re.M))
    messages=re.findall(r'^\s*(\w+)(--?>>)(\w+):\s*(.+)$',block,re.M)
    assert participants and messages and all(a in participants and b in participants for a,_,b,_ in messages)
    names=list(participants); width=max(12,len(names)*2.9);height=max(6,2+len(messages)*.7)
    fig,ax=plt.subplots(figsize=(width,height));ax.axis('off');ax.set_xlim(0,width);ax.set_ylim(0,height)
    ax.text(.1,height-.12,f'PharmaSovereign-TN | Séquence finale {idx}',fontsize=18,color=COL,weight='bold',va='top')
    positions={n:(i+.5)*width/len(names) for i,n in enumerate(names)}
    for n,x in positions.items():
        w=width/len(names)-.27;box(ax,x-w/2,height-1.16,w,.58,fill=COL,line=COL)
        ax.text(x,height-.87,participants[n],fontsize=9.6,color='white',weight='bold',ha='center',va='center',zorder=5)
        ax.plot([x,x],[.35,height-1.2],color=EDGE,ls='--',lw=1,zorder=1)
    for i,(a,arrow,b,text) in enumerate(messages):
        y=height-1.75-i*(height-2.15)/len(messages);xa,xb=positions[a],positions[b]
        if xa==xb:
            ax.plot([xa,xa+.5,xa+.5,xa],[y,y,y-.21,y-.21],color=COL,lw=1.2);ax.annotate('',xy=(xa,y-.21),xytext=(xa+.5,y-.21),arrowprops={'arrowstyle':'->','color':COL}); mid=xa+.28
        else:
            ax.annotate('',xy=(xb,y),xytext=(xa,y),arrowprops={'arrowstyle':'->','color':COL,'linestyle':'--' if arrow.startswith('--') else '-','lw':1.2});mid=(xa+xb)/2
        ax.text(mid,y+.12,text,fontsize=9,ha='center',va='bottom',color=INK,bbox={'fc':'white','ec':'none','pad':1.3})
    save(fig,f'{idx+2:02d}_sequence_{idx}')
for svg in dest.glob('*.svg'):
    svg.write_text('\n'.join(line.rstrip() for line in svg.read_text().splitlines())+'\n')
print('[PASS] UML images exported from final source: 12 domain models, 16 associations,',len(blocks)-1,'sequences')
