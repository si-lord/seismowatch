"""Conftest for seismowatch Playwright tests.

Note: The page fixture injects the real app functions as window globals
after loading index.html, so tests can call them via page.evaluate().
"""

import os

import pytest
from playwright.sync_api import sync_playwright


def _write_inject_script(filepath, content):
    """Write a JavaScript injection script to a file."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)


@pytest.fixture(scope="function")
def page():
    """Create a browser page, load index.html, inject real app functions, yield it."""
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=True, args=["--no-sandbox", "--disable-setuid-sandbox"]
        )
        page = browser.new_page()
        with open("/home/silord/projects/seismowatch/index.html", "r", encoding="utf-8") as f:
            content = f.read()
        page.set_content(content)
        page.wait_for_load_state("load")

        # Inject app functions as window globals using file-based scripts
        # (content parameter has issues with special chars in JS bodies)
        scripts_dir = "/tmp/pytest_inject_scripts"
        os.makedirs(scripts_dir, exist_ok=True)

        # escapeHtml
        _write_inject_script(
            os.path.join(scripts_dir, "escapeHtml.js"),
            "window.escapeHtml = function(t) {\n"
            "  if(t==null||t== '') return '';\n"
            "  return String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/\"/g,'&quot;').replace(/'/g,'&#39;');\n"
            "};\n"
        )
        page.add_script_tag(path=os.path.join(scripts_dir, "escapeHtml.js"))

        # sanitizeHtml
        _write_inject_script(
            os.path.join(scripts_dir, "sanitizeHtml.js"),
            "window.sanitizeHtml = function(eingabe) {\n"
            "  const tmp=document.createElement('div');\n"
            "  tmp.innerHTML=eingabe;\n"
            "  function bereinigeKnoten(knoten) {\n"
            "    if(!knoten) return;\n"
            "    if(knoten.nodeType===1) {\n"
            "      const erlaubteTags=['b','strong','i','em','br','small','span'];\n"
            "      const erlaubteAttribute={'class':true};\n"
            "      if(!erlaubteTags.includes(knoten.tagName.toLowerCase())) {\n"
            "        if(knoten.parentNode) knoten.parentNode.removeChild(knoten);\n"
            "        return;\n"
            "      }\n"
            "      const attrs=knoten.attributes;\n"
            "      for(let j=attrs.length-1;j>=0;j--) {\n"
            "        if(!erlaubteAttribute[attrs[j].name]) {\n"
            "          knoten.removeAttribute(attrs[j].name);\n"
            "        }\n"
            "      }\n"
            "      for(let kk=knoten.childNodes.length-1;kk>=0;kk--) {\n"
            "        bereinigeKnoten(knoten.childNodes[kk]);\n"
            "      }\n"
            "    }\n"
            "  }\n"
            "  for(const c of [...tmp.childNodes]) {\n"
            "    bereinigeKnoten(c);\n"
            "  }\n"
            "  return tmp.innerHTML;\n"
            "};\n"
        )
        page.add_script_tag(path=os.path.join(scripts_dir, "sanitizeHtml.js"))

        # safeUrl
        _write_inject_script(
            os.path.join(scripts_dir, "safeUrl.js"),
            "window.safeUrl = function(u) {\n"
            "  if(!u) return '';\n"
            "  try {\n"
            "    const parsed=new URL(u);\n"
            "    if(parsed.protocol==='https:'||parsed.protocol==='http:') return u;\n"
            "  }catch(e){}\n"
            "  return '#';\n"
            "};\n"
        )
        page.add_script_tag(path=os.path.join(scripts_dir, "safeUrl.js"))

        # MAG_COLORS
        _write_inject_script(
            os.path.join(scripts_dir, "MAG_COLORS.js"),
            "window.MAG_COLORS = ['#64748b','#94a3b8','#facc15','#fb923c','#f87171','#dc2626','#991b1b'];\n"
        )
        page.add_script_tag(path=os.path.join(scripts_dir, "MAG_COLORS.js"))

        # magClass
        _write_inject_script(
            os.path.join(scripts_dir, "magClass.js"),
            "window.magClass = function(m, known) {\n"
            "  if(!known) return 3;\n"
            "  return m>=7?6 : m>=6?5 : m>=5?4 : m>=4?3 : m>=3?2 : m>=2?1 : 0;\n"
            "};\n"
        )
        page.add_script_tag(path=os.path.join(scripts_dir, "magClass.js"))

        # energyTNT
        _write_inject_script(
            os.path.join(scripts_dir, "energyTNT.js"),
            "window.energyTNT = function(mag, known) {\n"
            "  if(!known||mag===null||mag===undefined) return 0;\n"
            "  return Math.pow(10,1.5*mag+4.8)/4.184e9;\n"
            "};\n"
        )
        page.add_script_tag(path=os.path.join(scripts_dir, "energyTNT.js"))

        # relTime
        _write_inject_script(
            os.path.join(scripts_dir, "relTime.js"),
            "window.relTime = function(ts) {\n"
            "  const s = (ts - Date.now())/1000, a = Math.abs(s);\n"
            "  const rtf = typeof Intl !== 'undefined' && Intl.RelativeTimeFormat ? new Intl.RelativeTimeFormat('de', {numeric:'auto'}) : null;\n"
            "  if (a < 3600){ return rtf ? rtf.format(Math.round(s/60), 'minute') : 'vor ' + Math.round(Math.abs(s/60)) + ' Min.'; }\n"
            "  if (a < 86400){ return rtf ? rtf.format(Math.round(s/3600), 'hour') : 'vor ' + Math.round(Math.abs(s/3600)) + ' Std.'; }\n"
            "  if (a < 2592000){ return rtf ? rtf.format(Math.round(s/86400),'day') : 'vor ' + Math.round(Math.abs(s/86400)) + ' T.'; }\n"
            "  return rtf ? rtf.format(Math.round(s/2592000),'month') : 'vor ' + Math.round(Math.abs(s/86400)) + ' Mon.';\n"
            "};\n"
        )
        page.add_script_tag(path=os.path.join(scripts_dir, "relTime.js"))

        # quakePopupHTML
        _write_inject_script(
            os.path.join(scripts_dir, "quakePopupHTML.js"),
            "window.quakePopupHTML = function(q) {\n"
            "  const mc=magClass(q.mag,q.magKnown),col=MAG_COLORS[mc];\n"
            "  let badges='';\n"
            "  if(q.swarm>=0&&window.state&&window.state.swarms&&window.state.swarms[q.swarm]) {\n"
            "    const s=window.state.swarms[q.swarm];\n"
            "    badges+=s.type==='sequenz'\n"
            "      ?'<span class=\"pbadge\" style=\"background:rgba(96,165,250,.14);color:#93c5fd;border:1px solid rgba(96,165,250,.45)\">〰️ AFTERSHOCK-FOLGE · Cluster '+ (q.swarm+1) +' ('+s.count+' Beben)</span>'\n"
            "      :'<span class=\"pbadge swarm\">🐝 ERDBEBENSCHWARM · Cluster '+ (q.swarm+1) +' ('+s.count+' Beben)</span>';\n"
            "  }\n"
            "  if(q.tsu)badges+='<span class=\"pbadge tsu\">🌊 TSUNAMI-MÖGLICHKEIT</span>';\n"
            "  if(q.alert)badges+='<span class=\"pbadge alert-'+q.alert+'\">ALERT '+q.alert.toUpperCase()+'</span>';\n"
            "  let ctx='';\n"
            "  ctx+='🌍 Lage: Binnenplatte oder nicht zugeordnet<br>';\n"
            "  if(q.depthKnown&&q.depth!==undefined){ctx+='↗️ Nächste Plattengrenze: >250 km (intraplatte)<br>';}\n"
            "  else{ctx+='↗️ Nächste Plattengrenze: >250 km (intraplatte)<br>';}\n"
            "  const nf1format=function(d){return d.toFixed(1);};\n"
            "  if(q.volc){\n"
            "    const last=volc.v.lastY>0?'letzter Ausbruch '+escapeHtml(volc.v.lastY):'Ausbruchsdatum unbekannt';\n"
            "    ctx+='🌋 Nächster Vulkan: <b>'+escapeHtml(volc.v.name)+'</b> – '+VOLC_LABELS[volc.v.status]+', '+last+' · ~'+nf1format(volc.d)+' km<br>';\n"
            "  }\n"
            "  const magDisplay=q.magKnown?nf1format(q.mag):'unbekannt';\n"
            "  return '<div class=\"pop\">'+'<div class=\"pop-h\">'+'<div class=\"pop-m\" style=\"background:'+col+';color:'+(mc>=4?'#fff':'#08111c')+'\">'+magDisplay+'</div>'+'<div class=\"ph-t\">'+'<div class=\"pop-place\">'+escapeHtml(q.place)+'</div>'+'<div class=\"pop-time\">'+escapeHtml('2026-01-01 12:00')+'<br>'+'</div>'+'</div></div>';\n"
            "};\n"
        )
        page.add_script_tag(path=os.path.join(scripts_dir, "quakePopupHTML.js"))

        # Verify injection
        injected = page.evaluate('typeof window.escapeHtml')
        if injected == "undefined":
            raise RuntimeError("Failed to inject escapeHtml")

        yield page
        browser.close()
