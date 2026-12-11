"""Local desktop editor: drafts are saved outside the public repository."""
import datetime as dt
import json
import tempfile
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import webbrowser
from editorial_cms import ROOT, TEMPLATE, CATALOG, validate, page, plan

DRAFTS=Path.home()/"PressSport-Editorial-Drafts"
DRAFTS.mkdir(exist_ok=True)
app=tk.Tk()
app.title("PRESS & SPORT — Editorial CMS V1 / STAGING")
app.geometry("1080x850")
style=ttk.Style(app)
style.theme_use("clam")
style.configure("Header.TLabel",font=("Segoe UI",22,"bold"),foreground="#b91c1c")
frame=ttk.Frame(app,padding=16)
frame.pack(fill="both",expand=True)
ttk.Label(frame,text="PRESS & SPORT  |  Editorial CMS",style="Header.TLabel").pack(anchor="w")
ttk.Label(frame,text="Bozze private locali • Nessuna pubblicazione automatica • P&S Newsletter invariato").pack(anchor="w",pady=(0,12))
form=ttk.Frame(frame)
form.pack(fill="x")
form.columnconfigure(1,weight=1)
fields={}
for i,(k,label,default) in enumerate([
 ("title","Titolo",""),("slug","URL / slug",""),("description","Descrizione SEO",""),
 ("category","Categoria","Media"),("author","Autore","Paolo Savio"),
 ("date","Data ISO",dt.date.today().isoformat()),("tags","Tag",""),
 ("cover","Copertina asset locale",""),("cover_alt","Testo alternativo",""),("credit","Credito foto","")]):
    ttk.Label(form,text=label).grid(row=i,column=0,sticky="w",padx=(0,12),pady=2)
    v=tk.StringVar(value=default)
    fields[k]=v
    ttk.Entry(form,textvariable=v).grid(row=i,column=1,sticky="ew",pady=2)
ttk.Label(frame,text="Testo articolo • ## Titolo sezione • **grassetto** • [fonte](https://...)").pack(anchor="w",pady=(12,3))
body=tk.Text(frame,wrap="word",undo=True,font=("Segoe UI",12))
body.pack(fill="both",expand=True)
status=tk.StringVar(value="Pronto. Le bozze non vengono inviate a GitHub.")
ttk.Label(frame,textvariable=status,wraplength=950).pack(anchor="w",pady=6)
def current():
    return dict({k:v.get() for k,v in fields.items()},body=body.get("1.0","end-1c"))
def action(fn):
    try: fn()
    except Exception as exc:
        status.set("FAIL: "+str(exc))
        messagebox.showerror("Editorial CMS",str(exc))
def save():
    f=filedialog.asksaveasfilename(initialdir=DRAFTS,defaultextension=".json",filetypes=[("Bozza JSON","*.json")])
    if not f:return
    p=Path(f).resolve()
    if p.is_relative_to(ROOT.resolve()):
        raise ValueError("Salva la bozza fuori dal repository pubblico.")
    p.write_text(json.dumps(current(),ensure_ascii=False,indent=2),encoding="utf-8")
    status.set("PASS: bozza salvata in "+str(p))
def load():
    f=filedialog.askopenfilename(initialdir=DRAFTS,filetypes=[("Bozza JSON","*.json")])
    if not f:return
    data=json.loads(Path(f).read_text(encoding="utf-8-sig"))
    for k,v in fields.items():v.set(data.get(k,""))
    body.delete("1.0","end")
    body.insert("1.0",data.get("body",""))
    status.set("PASS: bozza caricata")
def preview():
    a=validate(current())
    entries=json.loads((ROOT/CATALOG).read_text(encoding="utf-8"))
    content=page(a,(ROOT/TEMPLATE).read_text(encoding="utf-8"),max(x["number"] for x in entries)+1)
    content=content.replace("<head>",'<head><base href="'+(ROOT/"articoli").as_uri()+'/">',1)
    with tempfile.NamedTemporaryFile(mode="w",suffix=".html",encoding="utf-8",delete=False) as f:
        f.write(content)
        path=Path(f.name)
    webbrowser.open(path.as_uri())
    status.set("PASS: anteprima locale; nessun contenuto online")
def check():
    files=plan(current())
    status.set("PASS dry run: "+", ".join(files))
def stage():
    files=plan(current())
    if not messagebox.askyesno("Staging locale","Generare i quattro file nel checkout locale? Non verranno pubblicati."):return
    for name,content in files.items():
        target=ROOT/name
        tmp=target.with_name(target.name+".cms.tmp")
        tmp.write_text(content,encoding="utf-8")
        tmp.replace(target)
    status.set("PASS: file generati localmente. Nessun commit, push o invio.")
bar=ttk.Frame(frame)
bar.pack(fill="x")
for label,fn in [("Apri bozza",load),("Salva bozza",save),("Anteprima",preview),("Verifica",check),("Genera staging",stage)]:
    ttk.Button(bar,text=label,command=lambda f=fn:action(f)).pack(side="left",padx=3)
app.mainloop()
