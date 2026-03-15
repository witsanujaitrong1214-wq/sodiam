# -*- coding: utf-8 -*-
import json
import secrets
import socket
import threading
import webbrowser
from copy import deepcopy
from datetime import datetime
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

APP_TITLE = "The Chronicles of Sodium - D&D Adventure"
BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "sodium_data.json"
BACKUP_DIR = BASE_DIR / "sodium_backups"
BIND_HOST = "0.0.0.0"
LOCAL_HOST = "127.0.0.1"
DEFAULT_PORTS = [8080, 8765, 5500, 9000, 12000]
PET_STATUSES = ["ร่วมเดินทาง", "มีชีวิต", "เสียชีวิต", "แยกทาง"]
MAX_HISTORY_ITEMS = 40
ADMIN_SESSIONS = set()

DEFAULT_DATA = {
    "home": {"title":"ตำนานของโซเดียม","subtitle":"มหากาพย์แห่งเวทมนตร์ ฟันเฟือง และแสงแห่งการค้นคว้า"},
    "character": {
        "name":"โซเดียมคลอไรด์ (Sodium Chloride)","nickname":"โซเดียม","race":"Rock Gnome","class":"Wizard","level":"2",
        "subclass":"School of Transmutation","concept":"นักวิทยาศาสตร์สติเฟื่องสายเวทมนตร์","title":"นักวิจัยแห่งแสงบริสุทธิ์",
        "hp":"14","mp":"—","ac":"15","speed":"25 ฟุต","spell_attack":"+5","spell_save_dc":"13",
        "str":"8 (-1)","dex":"14 (+2)","con":"14 (+2)","int":"16 (+3)","wis":"12 (+1)","cha":"10 (+0)",
        "concept_details":"มองโลกผ่านสมการ ตัวเลข และสูตรเคมี / ไม่เชื่อเรื่องลี้ลับแบบไร้เหตุผล / ใช้อุปกรณ์ช่างกลและสารเคมีแทนการร่ายเวทแบบทั่วไป",
        "features":["Gnome Cunning","Rock Gnome Tinker"],
        "skills":["Arcana","Investigation","Medicine"],
        "cantrips":["Mage Hand","Poison Spray","Minor Illusion"],
        "prepared_spells":["Mage Armor","Grease","Ray of Sickness","Detect Magic","Tasha’s Hideous Laughter"],
        "inventory":["Spellbook","Alchemist’s Supplies","Tinker's Tools","Component Pouch"],
        "backstory":"อดีตนักวิจัยผู้เชื่อว่าทุกสิ่งต้องเสื่อมสลายตามกฎเอนโทรปี",
        "goal":"ตามหาตัวอย่างทางชีวภาพของยูนิคอร์น",
        "story_summary":"โซเดียมออกเดินทางเพื่อตรวจสอบว่าความศักดิ์สิทธิ์ของยูนิคอร์นสามารถอธิบายผ่านวิทยาศาสตร์ได้จริงหรือไม่",
        "portrait_data":""
    },
    "friends": [],
    "pets": [],
    "comments": [],
    "contact_messages": [],
    "theme": {
        "site_title":"Grand Character Codex & Public Wiki",
        "hero_subtitle":"หน้าแรกนี้เป็นหน้าสรุปและแสดงผลรวมของข้อมูลทั้งหมดในสไตล์เกมอนิเมะ",
        "background_image":"",
        "panel_background_image":"",
        "logo_image":"",
        "admin_extra_image":"",
        "bg_gradient_start":"#07111d",
        "bg_gradient_mid":"#102448",
        "bg_gradient_end":"#0c1f39",
        "accent_primary":"#f2d590",
        "accent_secondary":"#ff8cd0",
        "accent_tertiary":"#845dff",
        "text_main":"#f5f8ff",
        "show_story_summary":True,
        "show_timeline":True,
        "show_friends":True,
        "show_pets":True,
        "show_inventory":True,
        "show_spells":True,
        "show_skills":True,
        "show_goal":True,
        "show_title_card":True,
        "show_gallery":True,
        "rarity_label":"Legendary Archivist",
        "opening_quote":"ทุกบันทึกคือเศษเสี้ยวของชีวิต และทุกชีวิตสมควรถูกจดจำอย่างงดงาม"
    },
    "site_settings": {
        "active_companion":"","public_edit_enabled":True,"public_allow_portrait_upload":True,
        "public_allow_friend_edit":True,"public_allow_pet_edit":True,
        "admin_password":"SodiumAdmin#2026","admin_recovery_code":"SodiumRecovery#2026"
    },
    "logs":[{"title":"บทที่ 1: ชัยชนะและควันปืน","date":"บันทึกล่าสุด","content":"การต่อสู้กับมอนสเตอร์ตัวนั้นจบลงแล้ว","image":"","video_url":""}],
    "free_notes":"พื้นที่สำหรับบันทึกอิสระ",
    "chat_history":[{"role":"system","message":"ยินดีต้อนรับสู่สมุดบันทึกของโซเดียม"}],
    "updated_at":""
}

def normalize_data(data):
    merged = deepcopy(DEFAULT_DATA)
    if isinstance(data, dict):
        for key in ["home","character","site_settings","theme"]:
            if isinstance(data.get(key), dict):
                merged[key].update(data[key])
        if isinstance(data.get("logs"), list):
            merged["logs"] = []
            for item in data["logs"]:
                if isinstance(item, dict):
                    merged["logs"].append({
                        "title": str(item.get("title","")).strip(),
                        "date": str(item.get("date","")).strip(),
                        "content": str(item.get("content","")).strip(),
                        "image": str(item.get("image","")).strip(),
                        "video_url": str(item.get("video_url","")).strip()
                    })
        if isinstance(data.get("friends"), list):
            merged["friends"] = [{"name":str(x.get("name","")).strip(),"race":str(x.get("race","")).strip(),"image":str(x.get("image","")).strip()} for x in data["friends"] if isinstance(x,dict)]
        if isinstance(data.get("pets"), list):
            pets=[]
            for x in data["pets"]:
                if isinstance(x,dict):
                    status = str(x.get("status","ร่วมเดินทาง")).strip()
                    if status not in PET_STATUSES: status = "ร่วมเดินทาง"
                    pets.append({"name":str(x.get("name","")).strip(),"race":str(x.get("race","")).strip(),"status":status,"image":str(x.get("image","")).strip()})
            merged["pets"] = pets
        if isinstance(data.get("comments"), list):
            merged["comments"] = [{"name": str(x.get("name", "")).strip(), "message": str(x.get("message", "")).strip(), "date": str(x.get("date", "")).strip()} for x in data["comments"] if isinstance(x, dict)]
        if isinstance(data.get("contact_messages"), list):
            merged["contact_messages"] = [{"email": str(x.get("email", "")).strip(), "message": str(x.get("message", "")).strip(), "date": str(x.get("date", "")).strip()} for x in data["contact_messages"] if isinstance(x, dict)]
        if isinstance(data.get("free_notes"), str): merged["free_notes"] = data["free_notes"]
        if isinstance(data.get("chat_history"), list): merged["chat_history"] = data["chat_history"]
        if isinstance(data.get("updated_at"), str): merged["updated_at"] = data["updated_at"]
    return merged

def ensure_storage():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    if not DATA_FILE.exists():
        data = normalize_data({})
        data["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

def load_data():
    ensure_storage()
    try:
        return normalize_data(json.loads(DATA_FILE.read_text(encoding="utf-8")))
    except Exception:
        data = normalize_data({})
        data["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return data

def trim_history():
    for f in sorted(BACKUP_DIR.glob("sodium_data_backup_*.json"), reverse=True)[MAX_HISTORY_ITEMS:]:
        try: f.unlink()
        except Exception: pass

def save_data(data, create_backup=True):
    ensure_storage()
    data = normalize_data(data)
    data["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if create_backup and DATA_FILE.exists():
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        (BACKUP_DIR / f"sodium_data_backup_{stamp}.json").write_text(DATA_FILE.read_text(encoding="utf-8"), encoding="utf-8")
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    trim_history()
    return data

def list_history():
    ensure_storage()
    return [{"filename":f.name,"modified":datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")} for f in sorted(BACKUP_DIR.glob("sodium_data_backup_*.json"), reverse=True)]

def restore_history(filename):
    target = BACKUP_DIR / Path(filename).name
    if not target.exists(): raise FileNotFoundError("ไม่พบไฟล์ประวัติที่ต้องการ")
    return save_data(json.loads(target.read_text(encoding="utf-8")), create_backup=True)

def delete_history_file(filename):
    target = BACKUP_DIR / Path(filename).name
    if not target.exists():
        raise FileNotFoundError("ไม่พบไฟล์ประวัติที่ต้องการลบ")
    target.unlink()
    return {"ok": True}

def parse_cookie(header_value):
    jar = cookies.SimpleCookie()
    if header_value: jar.load(header_value)
    return jar

def get_session_token(handler):
    morsel = parse_cookie(handler.headers.get("Cookie")).get("admin_session")
    return morsel.value if morsel else ""

def is_admin_authenticated(handler):
    return get_session_token(handler) in ADMIN_SESSIONS

def require_admin(handler):
    if not is_admin_authenticated(handler):
        handler._send_json({"ok":False,"message":"ต้องเข้าสู่ระบบแอดมินก่อน"}, status=403)
        return False
    return True

PORTAL_HTML = """<!doctype html><html lang='th'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Portal</title><style>body{margin:0;font-family:Segoe UI,Tahoma,sans-serif;color:#eef3fb;background:linear-gradient(135deg,#07111d 0%,#10223a 35%,#0b1730 100%);min-height:100vh}.wrap{min-height:100vh;display:flex;align-items:center;justify-content:center;padding:28px}.card{max-width:1100px;width:100%;background:rgba(8,22,38,.94);border:1px solid rgba(214,177,105,.36);border-radius:28px;padding:30px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:22px;margin-top:22px}.box{padding:24px;border-radius:22px;background:linear-gradient(180deg,#112945,#0c2036);border:1px solid rgba(208,171,99,.28);cursor:pointer}.btn{display:inline-block;margin-top:16px;padding:12px 18px;border-radius:14px;background:linear-gradient(180deg,#1b4069,#102942);border:1px solid rgba(208,171,99,.48);color:#fff1cb;text-decoration:none;font-weight:800;cursor:pointer}@media (max-width:820px){.grid{grid-template-columns:1fr}}</style></head><body><div class='wrap'><div class='card'><h1 style='color:#e8cc91'>Portal of the Character Archive</h1><p>เลือกเข้าเว็บไซต์สาธารณะหรือแอดมิน</p><div class='grid'><div class='box' onclick="location.href='/public'"><h2>เว็บไซต์สาธารณะ</h2><button class='btn' type='button' onclick="event.stopPropagation(); location.href='/public'">เข้า /public</button></div><div class='box' onclick="location.href='/admin'"><h2>เว็บไซต์แอดมิน</h2><button class='btn' type='button' onclick="event.stopPropagation(); location.href='/admin'">เข้า /admin</button></div></div></div></div></body></html>"""

PUBLIC_HTML = """<!doctype html><html lang='th'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Grand Character Wiki</title><style>
:root{--bg1:#07111d;--bg2:#102448;--bg3:#0c1f39;--primary:#f2d590;--secondary:#ff8cd0;--tertiary:#845dff;--textMain:#f5f8ff;--glow:#76ff9f}
*{box-sizing:border-box} .particleCanvas{position:fixed;inset:0;pointer-events:none;z-index:0;opacity:.85}.ornament{position:absolute;width:110px;height:110px;border:1px solid rgba(255,220,151,.22);transform:rotate(45deg);opacity:.18;filter:blur(.2px)}.ornament.tl{top:18px;left:18px}.ornament.br{bottom:18px;right:18px}.rarityPill{display:inline-flex;align-items:center;gap:8px;padding:8px 14px;border-radius:999px;background:linear-gradient(180deg,rgba(255,176,94,.22),rgba(255,82,170,.16));border:1px solid rgba(255,220,151,.28);box-shadow:0 0 20px rgba(255,174,92,.12)}.quoteCard{position:relative;overflow:hidden}.quoteCard:before{content:'“';position:absolute;left:14px;top:-18px;font-size:4rem;color:rgba(255,220,151,.14);font-weight:900}.quoteText{font-style:italic;line-height:1.8;color:#fff3d6}.thumbRow{display:grid;grid-template-columns:repeat(auto-fit,minmax(72px,1fr));gap:10px;margin-top:12px}.thumbBtn{padding:0;border:none;background:transparent}.thumbBtn img{width:100%;height:68px;object-fit:cover;border-radius:12px;border:1px solid rgba(255,220,151,.18);opacity:.78}.thumbBtn.active img{opacity:1;box-shadow:0 0 0 2px rgba(255,220,151,.28),0 0 18px rgba(118,255,159,.18)}.lightboxNav{position:absolute;top:50%;transform:translateY(-50%);width:58px;height:58px;border-radius:999px;font-size:1.2rem}.lightboxPrev{left:-18px}.lightboxNext{right:-18px}
body{margin:0;font-family:'Segoe UI',Tahoma,sans-serif;color:var(--textMain);background:linear-gradient(135deg,var(--bg1),var(--bg2),var(--bg3));min-height:100vh;background-size:cover;background-position:center;background-attachment:fixed}
.page{max-width:1680px;margin:0 auto;padding:22px 18px 34px;display:grid;grid-template-columns:1.02fr 1.18fr;gap:20px}
.left{min-height:860px;border-radius:30px;position:relative;overflow:hidden;background:radial-gradient(circle at 50% 8%, rgba(182,224,255,.22), transparent 26%),linear-gradient(180deg,#203f6f,#0c1422);box-shadow:0 24px 44px rgba(0,0,0,.42), inset 0 0 0 1px rgba(253,225,165,.18)}
.leftBg{position:absolute;inset:0;background-size:cover;background-position:center;opacity:.32}
.left:after{content:'';position:absolute;left:0;right:0;bottom:0;height:44%;background:linear-gradient(180deg,transparent 0%,rgba(7,10,18,.08) 20%,rgba(7,10,18,.88) 100%)}
.stage{position:absolute;inset:0;display:flex;align-items:flex-end;justify-content:center;padding:24px;z-index:2}
.actors{position:relative;width:min(96%,820px);aspect-ratio:4/5}
.mainPortrait{position:absolute;left:50%;bottom:0;transform:translateX(-50%);width:min(80%,590px);height:100%;object-fit:contain;filter:drop-shadow(0 24px 38px rgba(0,0,0,.62))}
.placeholder{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:#f0d8a4;text-align:center;padding:24px}
.petWrap{position:absolute;right:0;bottom:48px;width:190px;display:none;z-index:3;flex-direction:column;align-items:center;gap:8px}
.petWrap img{width:100%;aspect-ratio:1/1;object-fit:contain;filter:drop-shadow(0 12px 20px rgba(0,0,0,.45))}
.petName{background:rgba(19,36,62,.95);border:1px solid rgba(251,218,141,.45);padding:7px 12px;border-radius:999px;text-align:center;color:#fff1cb;font-weight:800}
.right{position:relative;overflow:hidden;border-radius:26px;padding:18px;background:linear-gradient(180deg, rgba(11,28,52,.96), rgba(7,18,33,.98));border:1px solid rgba(255,220,151,.48);box-shadow:0 22px 42px rgba(0,0,0,.42)}
.panelBg{position:absolute;inset:0;background-size:cover;background-position:center;opacity:.18}
.frame{position:relative;z-index:1}
.header{text-align:center;padding-bottom:14px;border-bottom:1px solid rgba(255,220,151,.26)}
.header h1{margin:0;color:var(--primary);font-size:2.2rem;text-shadow:0 0 18px rgba(255,230,172,.2)}
.logoWrap img{max-width:180px;max-height:120px;object-fit:contain;filter:drop-shadow(0 12px 24px rgba(0,0,0,.4))}
.subtitle{color:#dbe8ff;margin-top:8px}
.tabs{display:flex;gap:10px;justify-content:center;flex-wrap:wrap;margin-top:16px}
.tab{padding:10px 18px;border-radius:14px;border:1px solid rgba(255,219,146,.34);background:linear-gradient(180deg,rgba(36,67,112,.92),rgba(17,35,62,.92));color:#f8e7b8;font-weight:800;cursor:pointer}
.tab.active{background:linear-gradient(180deg,var(--secondary),var(--tertiary));color:#fff}
.panel{display:none}.panel.active{display:block}
.card{background:linear-gradient(180deg, rgba(18,39,70,.96), rgba(10,23,42,.96));border:1px solid rgba(129,179,255,.14);border-radius:20px;padding:16px;margin-top:14px;box-shadow:inset 0 0 0 1px rgba(255,255,255,.02)}
.heroCard{padding:18px 18px 16px}
.heroName{font-size:2.7rem;line-height:1.05;font-weight:900;margin:0;color:#fff}
.heroTitle{margin-top:6px;font-size:1.15rem;color:#d8e6ff}
.metaRow{display:flex;gap:16px;flex-wrap:wrap;margin-top:10px;color:#edf2ff}
.badge{display:inline-flex;align-items:center;gap:8px;padding:8px 12px;border-radius:999px;background:rgba(11,25,46,.92);border:1px solid rgba(255,220,151,.24)}
.levelWrap{margin-top:14px}
.levelLabel{display:flex;justify-content:space-between;gap:12px;align-items:center;font-weight:800;color:#e9f6ef}
.levelTrack{display:grid;grid-template-columns:repeat(10,1fr);gap:8px;margin-top:10px}
.levelPip{height:12px;border-radius:999px;background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.08)}
.levelPip.on{background:linear-gradient(180deg,#87ffb0,#30df72);box-shadow:0 0 16px rgba(118,255,159,.65)}
.clockPanel{margin-top:18px;padding:12px;background:linear-gradient(180deg,rgba(10,25,45,.8),rgba(5,15,30,.9));border-radius:14px;border:1px solid rgba(118,255,159,.3);text-align:center;box-shadow:0 0 15px rgba(0,0,0,.5)}
.clockPanel .clockLabel{color:#76ff9f;font-weight:bold;font-size:1.05rem;margin-right:8px}
.clockPanel .clockTime{color:#fff;font-size:1.15rem;font-family:monospace;letter-spacing:1px}
.grid2,.grid3{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.grid3{grid-template-columns:repeat(3,1fr)}
.sectionTitle{margin:0 0 10px;color:var(--primary)}
.small{color:#d8e6ff}
.statsGrid{display:grid;grid-template-columns:repeat(6,1fr);gap:10px}
.statBox{padding:12px;border-radius:16px;background:linear-gradient(180deg,rgba(10,24,43,.98),rgba(7,18,31,.96));border:1px solid rgba(255,220,151,.12);text-align:center}
.statBox .k{font-size:.82rem;color:#cfe0ff}
.statBox .v{font-size:1.12rem;font-weight:900;margin-top:4px;color:#fff}
.entryGrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:14px}
.entry{background:linear-gradient(180deg, rgba(18,39,70,.98), rgba(10,23,42,.95));border:1px solid rgba(255,220,151,.18);border-radius:18px;padding:10px}
.entry img{width:100%;aspect-ratio:1/1;object-fit:cover;border-radius:14px;background:#0a1320;border:1px solid rgba(255,220,151,.2)}
.entry .name{font-weight:900;margin-top:10px;color:#ffe0a4}
.entry .race{color:#c8d8f6;font-size:.94rem}
.entry .status{display:inline-block;margin-top:8px;padding:6px 10px;border-radius:999px;background:#142945;border:1px solid rgba(255,220,151,.2);color:#fff1cb}
.timeline{display:grid;gap:14px}
.storyGallery{display:grid;grid-template-columns:88px 1fr 88px;gap:12px;align-items:center}
.galleryBtn{height:100%;min-height:260px;font-size:1.3rem}
.galleryStage{position:relative;border-radius:20px;overflow:hidden;border:1px solid rgba(255,220,151,.22);background:linear-gradient(180deg,rgba(16,32,58,.96),rgba(9,18,33,.96));min-height:260px;box-shadow:inset 0 0 0 1px rgba(255,255,255,.03),0 18px 34px rgba(0,0,0,.24)}
.galleryStage img{width:100%;height:360px;object-fit:cover;display:block;cursor:pointer}
.galleryOverlay{position:absolute;left:0;right:0;bottom:0;padding:18px;background:linear-gradient(180deg,transparent 0%,rgba(5,9,18,.18) 10%,rgba(5,9,18,.92) 100%)}
.galleryTitle{font-size:1.15rem;font-weight:900;color:#ffe4aa}
.galleryMeta{margin-top:4px;color:#d4e0f6;font-size:.92rem}
.galleryDesc{margin-top:8px;color:#f2f7ff;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.titem{position:relative;background:linear-gradient(180deg, rgba(18,39,70,.98), rgba(10,23,42,.95));border:1px solid rgba(255,220,151,.18);border-radius:22px;padding:14px 14px 16px;box-shadow:0 18px 30px rgba(0,0,0,.18), inset 0 0 0 1px rgba(255,255,255,.03)}
.titem:before{content:'';position:absolute;top:0;left:18px;right:18px;height:2px;background:linear-gradient(90deg,transparent 0%,rgba(255,225,160,.85) 18%,rgba(255,138,210,.75) 50%,rgba(132,93,255,.75) 82%,transparent 100%)}
.logFrame{margin-top:12px;padding:8px;border-radius:18px;background:linear-gradient(180deg,rgba(255,255,255,.02),rgba(0,0,0,.08));border:1px solid rgba(255,220,151,.14)}
.logImg{width:100%;max-height:420px;object-fit:cover;border-radius:14px;border:1px solid rgba(255,220,151,.22);display:block;cursor:pointer;box-shadow:0 14px 28px rgba(0,0,0,.28)}
.titem .tt{color:#ffe2a8;font-weight:900;font-size:1.08rem;letter-spacing:.2px}
.titem .td{font-size:.92rem;color:#d2ddf4;margin:6px 0 8px}
.logText{color:#f5f8ff;line-height:1.75;white-space:pre-wrap}
.empty{padding:22px;border-radius:14px;border:1px dashed rgba(255,220,151,.28);text-align:center;color:#efd7a5;background:rgba(12,21,35,.7)}
.lightbox{position:fixed;inset:0;background:rgba(3,7,16,.88);display:none;align-items:center;justify-content:center;padding:26px;z-index:9999;backdrop-filter:blur(6px)}
.lightbox.open{display:flex}
.lightboxInner{position:relative;max-width:min(1200px,94vw);max-height:92vh}
.lightboxImg{max-width:100%;max-height:86vh;object-fit:contain;border-radius:20px;border:1px solid rgba(255,220,151,.25);box-shadow:0 24px 50px rgba(0,0,0,.45)}
.lightboxClose{position:absolute;top:-12px;right:-12px;width:48px;height:48px;border-radius:999px;font-size:1.1rem}
.lightboxCaption{margin-top:12px;text-align:center;color:#eef3ff}
@media (max-width:760px){.storyGallery{grid-template-columns:1fr}.galleryBtn{min-height:auto}.galleryStage img{height:260px}}
.hidden{display:none}
.wiki-label{display:block;font-size:0.9rem;color:#dbe8ff;margin:12px 0 6px 4px;font-weight:bold}
textarea,input[type=text],input[type=file],select{width:100%;padding:11px 12px;border-radius:14px;background:#0f1f36;color:#eff5ff;border:1px solid rgba(255,220,151,.22);font:inherit}
textarea{min-height:110px;resize:vertical}
button{padding:10px 16px;border-radius:14px;border:1px solid rgba(255,220,151,.42);background:linear-gradient(180deg,#1d4c80,#153153);color:#fff4d2;font-weight:800;cursor:pointer}
.actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:10px}
.note{padding:14px;border-radius:16px;background:rgba(17,32,57,.92);border:1px solid rgba(255,220,151,.18);color:#dfebff}
@media (max-width:1220px){.page{grid-template-columns:1fr}.left{min-height:700px}}
@media (max-width:760px){.grid2,.grid3,.statsGrid{grid-template-columns:1fr 1fr}.heroName{font-size:2.1rem}}

/* SYNC UPDATE BANNER */
.update-alert { position:fixed; bottom:30px; left:50%; transform:translateX(-50%); background:linear-gradient(180deg, var(--secondary), var(--tertiary)); color:#fff; padding:12px 24px; border-radius:999px; font-weight:bold; cursor:pointer; box-shadow:0 10px 25px rgba(0,0,0,0.5); z-index:999; display:none; border:2px solid #fff; }
.update-alert.show { display:block; animation: popIn 0.3s ease-out; }
@keyframes popIn { 0% { bottom:-50px; opacity:0; } 100% { bottom:30px; opacity:1; } }

/* Video Gallery CSS */
.video-gallery-grid { display:grid; grid-template-columns:1fr 1fr; gap:16px; margin-top:14px; }
.video-container { position:relative; padding-bottom:56.25%; height:0; border-radius:12px; overflow:hidden; background:#000; border:1px solid rgba(255,220,151,.2); }
.video-container iframe { position:absolute; top:0; left:0; width:100%; height:100%; }
@media (max-width:760px) { .video-gallery-grid { grid-template-columns:1fr; } }
</style></head><body><canvas id='particleCanvas' class='particleCanvas'></canvas>

<div id="updateAlert" class="update-alert" onclick="loadFresh();this.classList.remove('show');window.scrollTo(0,0);">✨ มีข้อมูลอัปเดตใหม่จากผู้อื่น คลิกเพื่อรีเฟรชหน้าต่าง</div>

<div class='page'><section class='left'><div class='ornament tl'></div><div class='ornament br'></div><div id='leftBg' class='leftBg'></div><div class='stage'><div class='actors'><img id='mainPortrait' class='mainPortrait hidden'><div id='mainPlaceholder' class='placeholder'>ยังไม่มีภาพตัวละคร</div><div id='petWrap' class='petWrap'><img id='petStageImage'><div id='petStageName' class='petName'></div></div></div></div></section><section class='right'><div id='panelBg' class='panelBg'></div><div class='frame'><div class='header'><div id='logoWrap' class='logoWrap hidden'><img id='siteLogo'></div><h1 id='siteTitle'>Grand Character Codex & Public Wiki</h1><div id='heroSubtitle' class='subtitle'></div><div class='tabs'><button class='tab active' onclick="showTab('home',this)">หน้าแรก</button><button class='tab' onclick="showTab('editor',this)">แก้ไขแบบวิกิ</button><button class='tab' onclick="showTab('history',this)">ประวัติการแก้ไข</button><button id='friendsTabBtn' class='tab' onclick="showTab('friends',this)">เพื่อน</button><button id='petsTabBtn' class='tab' onclick="showTab('pets',this)">สัตว์เลี้ยง</button><button class='tab' onclick="showTab('comments',this)">ความคิดเห็น</button><button class='tab' onclick="showTab('contact',this)">ติดต่อแอดมิน</button></div></div>
<div id='tab-home' class='panel active'>
<div id='titleCard' class='card heroCard'><div class='rarityPill' id='rarityLabel'>Legendary Archivist</div>
<div class='heroName' id='charName'>-</div>
<div class='heroTitle' id='charTitle'>-</div>
<div class='metaRow'>
<div class='badge'>เผ่าพันธุ์ <span id='charRace'>-</span></div>
<div class='badge'>คลาส <span id='charClass'>-</span></div>
<div class='badge'>HP <span id='charHP'>-</span></div>
<div class='badge'>AC <span id='charAC'>-</span></div>
<div class='badge'>Speed <span id='charSpeed'>-</span></div>
</div>
<div class='levelWrap'><div class='levelLabel'><span>ระดับตัวละคร</span><span id='charLevelText'>Lv. -</span></div><div id='levelTrack' class='levelTrack'></div></div>
<div class='clockPanel'><span class='clockLabel'>⏱ เวลาเซิร์ฟเวอร์ (TH):</span><span id='realtimeClock' class='clockTime'>กำลังโหลด...</span></div>
</div>
<div class='grid2'><div class='card quoteCard'><h3 class='sectionTitle'>คำจารึกประจำตัวละคร</h3><div id='openingQuote' class='quoteText'>-</div></div><div class='card'><h3 class='sectionTitle'>ภาพรวมตัวละคร</h3><div id='charConceptBox'></div><div class='small' id='permissionsNote'></div></div></div>
<div class='grid2'><div id='summaryCard' class='card'><h3 class='sectionTitle'>เรื่องย่อ</h3><div id='charSummary'></div></div><div id='goalCard' class='card'><h3 class='sectionTitle'>เป้าหมายปัจจุบัน</h3><div id='charGoal'></div></div></div>
<div id='galleryCard' class='card'><h3 class='sectionTitle'>แกลเลอรีเหตุการณ์เด่น</h3><div id='storyGallery' class='storyGallery'><button id='galleryPrev' class='galleryBtn' onclick='moveGallery(-1)'>◀</button><div><div id='galleryStage' class='galleryStage'><div class='empty'>ยังไม่มีภาพประกอบเรื่องราว</div></div><div id='galleryThumbs' class='thumbRow'></div></div><button id='galleryNext' class='galleryBtn' onclick='moveGallery(1)'>▶</button></div></div>
<div id='videoCard' class='card'><h3 class='sectionTitle'>วิดีโอแกลเลอรีเหตุการณ์เด่น</h3><div id='videoGalleryGrid' class='video-gallery-grid'></div></div>
<div id='statsCard' class='card'><h3 class='sectionTitle'>ค่าสเตตัส</h3><div class='statsGrid'><div class='statBox'><div class='k'>STR</div><div class='v' id='stat_str'>-</div></div><div class='statBox'><div class='k'>DEX</div><div class='v' id='stat_dex'>-</div></div><div class='statBox'><div class='k'>CON</div><div class='v' id='stat_con'>-</div></div><div class='statBox'><div class='k'>INT</div><div class='v' id='stat_int'>-</div></div><div class='statBox'><div class='k'>WIS</div><div class='v' id='stat_wis'>-</div></div><div class='statBox'><div class='k'>CHA</div><div class='v' id='stat_cha'>-</div></div></div></div>
<div id='skillsCard' class='grid2'><div class='card'><h3 class='sectionTitle'>ทักษะ</h3><ul id='skillsList'></ul></div><div class='card'><h3 class='sectionTitle'>Cantrips</h3><ul id='cantripsList'></ul></div></div>
<div id='spellsCard' class='grid2'><div class='card'><h3 class='sectionTitle'>Prepared Spells</h3><ul id='preparedList'></ul></div><div id='inventoryCard' class='card'><h3 class='sectionTitle'>อุปกรณ์</h3><ul id='inventoryList'></ul></div></div>
<div id='timelineCard' class='card'><h3 class='sectionTitle'>ไทม์ไลน์การผจญภัย</h3><div id='timelineList' class='timeline'></div></div>
</div>

<div id='tab-editor' class='panel'>
<div class='note'><b>แก้ไขแบบวิกิ</b><div class='small'>ข้อมูลที่บันทึกจะรีโหลดจากระบบทันทีเพื่อให้ข้อมูลบนหน้าแรกตรงกับค่าที่แก้ไข 100%</div><div class='actions'><button id='btnWikiSave' onclick='saveWikiEdits()'>บันทึกการแก้ไขทั้งหมด</button></div></div>
<div class='grid2'>
<div class='card'>
<label class="wiki-label">ชื่อที่แสดง (Nickname)</label><input id='character_nickname'>
<label class="wiki-label">ชื่อเต็ม (Full Name)</label><input id='character_name'>
<label class="wiki-label">ฉายา / ตำแหน่ง</label><input id='character_title'>
<label class="wiki-label">เผ่าพันธุ์</label><input id='character_race'>
<label class="wiki-label">คลาส</label><input id='character_class'>
<label class="wiki-label">เลเวล</label><input id='character_level'>
<label class="wiki-label">สำนักเวท / สายย่อย</label><input id='character_subclass'>
<label class="wiki-label">คอนเซปต์สั้นๆ</label><input id='character_concept'>
<label class="wiki-label">รายละเอียดคอนเซปต์เชิงลึก</label><textarea id='character_concept_details'></textarea>
</div>
<div class='card'>
<label class="wiki-label">HP</label><input id='character_hp'>
<label class="wiki-label">MP</label><input id='character_mp'>
<label class="wiki-label">AC (เกราะ)</label><input id='character_ac'>
<label class="wiki-label">Speed</label><input id='character_speed'>
<label class="wiki-label">Spell Attack</label><input id='character_spell_attack'>
<label class="wiki-label">Spell Save DC</label><input id='character_spell_save_dc'>
<label class="wiki-label">ปูมหลัง (Backstory)</label><textarea id='character_backstory'></textarea>
<label class="wiki-label">เรื่องย่อของการเดินทาง</label><textarea id='character_story_summary'></textarea>
<label class="wiki-label">เป้าหมายปัจจุบัน</label><textarea id='character_goal'></textarea>
</div>
</div>
<div class='grid2'>
<div class='card'>
<label class="wiki-label">ความสามารถติดตัว (Features)</label><textarea id='character_features' placeholder="ใส่ข้อมูลบรรทัดละ 1 อย่าง"></textarea>
<label class="wiki-label">ทักษะ (Skills)</label><textarea id='character_skills' placeholder="ใส่ข้อมูลบรรทัดละ 1 อย่าง"></textarea>
<label class="wiki-label">เวทระดับศูนย์ (Cantrips)</label><textarea id='character_cantrips' placeholder="ใส่ข้อมูลบรรทัดละ 1 อย่าง"></textarea>
<label class="wiki-label">เวทที่เตรียมไว้ (Prepared Spells)</label><textarea id='character_prepared_spells' placeholder="ใส่ข้อมูลบรรทัดละ 1 อย่าง"></textarea>
<label class="wiki-label">สัมภาระ / อุปกรณ์ (Inventory)</label><textarea id='character_inventory' placeholder="ใส่ข้อมูลบรรทัดละ 1 อย่าง"></textarea>
</div>
<div class='card'>
<label class="wiki-label">อัปโหลดภาพตัวละครประจำวิกิ</label>
<input type='file' id='portraitFile' accept='image/*,.gif'>
<div class='actions' style="margin-bottom:20px;"><button id='btnPortraitSave' onclick='uploadPortrait()'>บันทึกภาพตัวละคร</button><button id='btnPortraitClear' onclick='clearPortrait()'>ลบภาพตัวละคร</button></div>
<hr style="border: 1px solid rgba(255,220,151,.22); margin-bottom: 20px;">
<label class="wiki-label">เพิ่มบันทึกการเดินทาง/ไทม์ไลน์ใหม่</label>
<input id='newLogTitle' placeholder='ชื่อเหตุการณ์ / ตอน'>
<input id='newLogDate' placeholder='วันที่ / สถานะ'>
<textarea id='newLogContent' placeholder='รายละเอียดเหตุการณ์'></textarea>
<label class="wiki-label" style='margin-top:10px;'>ภาพประกอบเนื้อเรื่อง (ไม่ใส่ก็ได้)</label>
<input type='file' id='newLogImage' accept='image/*,.gif'>
<label class="wiki-label" style='margin-top:10px;'>ลิงก์วิดีโอ YouTube (ไม่ใส่ก็ได้)</label>
<input id='newLogVideo' placeholder='https://www.youtube.com/watch?v=...'>
<button id='btnAddLog' onclick='addPublicLog()' style="margin-top:10px; width:100%;">เพิ่มบันทึกใหม่</button>
</div>
</div>
</div>

<div id='tab-history' class='panel'><div id='historyList'></div></div>
<div id='tab-friends' class='panel'><div class='card'><div class='small'>เพิ่มตัวละครที่รู้จักได้โดยใส่ชื่อ เผ่าพันธุ์ และอัปโหลดรูปภาพ</div>
<label class="wiki-label">ชื่อเพื่อน</label><input id='friendName'>
<label class="wiki-label">เผ่าพันธุ์ของเพื่อน</label><input id='friendRace'>
<label class="wiki-label">ภาพถ่ายเพื่อน</label><input type='file' id='friendImage' accept='image/*,.gif'>
<div class='actions'><button id='btnFriendAdd' onclick='addFriend()'>เพิ่มเพื่อน</button></div></div><div id='friendsGrid' class='entryGrid'></div></div>
<div id='tab-pets' class='panel'><div class='card'><div class='small'>เพิ่มสัตว์เลี้ยงได้โดยใส่ชื่อ เผ่าพันธุ์ สถานะ และอัปโหลดรูปภาพ</div>
<label class="wiki-label">ชื่อสัตว์เลี้ยง</label><input id='petName'>
<label class="wiki-label">เผ่าพันธุ์ของสัตว์เลี้ยง</label><input id='petRace'>
<label class="wiki-label">สถานะปัจจุบัน</label>
<select id='petStatus'><option>ร่วมเดินทาง</option><option>มีชีวิต</option><option>เสียชีวิต</option><option>แยกทาง</option></select>
<label class="wiki-label">ภาพถ่ายสัตว์เลี้ยง</label><input type='file' id='petImage' accept='image/*,.gif'>
<div class='actions'><button id='btnPetAdd' onclick='addPet()'>เพิ่มสัตว์เลี้ยง</button></div></div><div id='petsGrid' class='entryGrid'></div></div>

<div id='tab-comments' class='panel'>
<div class='card'>
<h3 class='sectionTitle'>แสดงความคิดเห็น</h3>
<input id='c-name' placeholder='ชื่อของคุณ (ไม่ระบุได้)'>
<textarea id='c-msg' placeholder='พิมพ์ความคิดเห็นที่นี่...'></textarea>
<div class='actions'><button onclick='submitComment()'>ส่งความคิดเห็น</button></div>
</div>
<div id='comments-list' class='grid2' style='margin-top:14px'></div>
</div>

<div id='tab-contact' class='panel'>
<div class='card'>
<h3 class='sectionTitle'>ติดต่อแอดมิน (ส่งข้อความลับ)</h3>
<div class='small' style='margin-bottom:10px;'>ข้อความนี้จะถูกส่งให้แอดมินอ่านหลังบ้านเพียงคนเดียว ไม่แสดงสาธารณะ</div>
<input id='m-email' placeholder='อีเมล หรือ ช่องทางติดต่อกลับ (ถ้ามี)'>
<textarea id='m-msg' placeholder='พิมพ์ข้อความถึงแอดมินที่นี่...'></textarea>
<div class='actions'><button onclick='submitContact()'>ส่งข้อความ</button></div>
</div>
</div>

</div></section></div><div id='lightbox' class='lightbox' onclick='closeLightbox(event)'><div class='lightboxInner'><button class='lightboxClose' onclick='forceCloseLightbox()'>✕</button><button class='lightboxNav lightboxPrev' onclick='event.stopPropagation();navigateLightbox(-1)'>◀</button><button class='lightboxNav lightboxNext' onclick='event.stopPropagation();navigateLightbox(1)'>▶</button><img id='lightboxImg' class='lightboxImg'><div id='lightboxCaption' class='lightboxCaption'></div></div></div>

<script>
let appData=null;let galleryIndex=0;let galleryTimer=null;let lightboxItems=[];let lightboxIndex=0;
const FIELD_KEYS=["name","nickname","title","race","class","level","subclass","concept","hp","mp","ac","speed","spell_attack","spell_save_dc","backstory","story_summary","goal","concept_details"];
function showTab(name,btn){document.querySelectorAll('.panel').forEach(e=>e.classList.remove('active'));document.querySelectorAll('.tab').forEach(e=>e.classList.remove('active'));document.getElementById('tab-'+name).classList.add('active');btn.classList.add('active')}
async function api(path,opts={}){const res=await fetch(path,Object.assign({headers:{'Content-Type':'application/json'}},opts));const ct=res.headers.get('Content-Type')||'';if(ct.includes('application/json')) return await res.json();throw new Error('Unexpected response')}
function listToText(v){return (v||[]).join('\\n')}
function textToList(v){return v.split('\\n').map(x=>x.trim()).filter(Boolean)}
function publicEditingEnabled(){return !!((appData.site_settings||{}).public_edit_enabled)}
function parseLevel(value){const n=parseInt(String(value||'').match(/\\d+/)?.[0]||'0',10);return Number.isFinite(n)?Math.max(0,Math.min(n,10)):0}
function buildLevelTrack(level){levelTrack.innerHTML='';for(let i=1;i<=10;i++){const el=document.createElement('div');el.className='levelPip'+(i<=level?' on':'');levelTrack.appendChild(el)}charLevelText.textContent='Lv. '+(level||'-')}
function setPortrait(src){if(src){mainPortrait.src=src;mainPortrait.classList.remove('hidden');mainPlaceholder.style.display='none'}else{mainPortrait.removeAttribute('src');mainPortrait.classList.add('hidden');mainPlaceholder.style.display='flex'}}
function applyTheme(t){rarityLabel.textContent=t.rarity_label||'Legendary Archivist';openingQuote.textContent=t.opening_quote||'ทุกบันทึกคือเศษเสี้ยวของชีวิต และทุกชีวิตสมควรถูกจดจำอย่างงดงาม';galleryCard.style.display=t.show_gallery===false?'none':'block';document.getElementById('videoCard').style.display=t.show_gallery===false?'none':'block';document.documentElement.style.setProperty('--bg1',t.bg_gradient_start||'#07111d');document.documentElement.style.setProperty('--bg2',t.bg_gradient_mid||'#102448');document.documentElement.style.setProperty('--bg3',t.bg_gradient_end||'#0c1f39');document.documentElement.style.setProperty('--primary',t.accent_primary||'#f2d590');document.documentElement.style.setProperty('--secondary',t.accent_secondary||'#ff8cd0');document.documentElement.style.setProperty('--tertiary',t.accent_tertiary||'#845dff');document.documentElement.style.setProperty('--textMain',t.text_main||'#f5f8ff');document.body.style.backgroundImage=t.background_image?`linear-gradient(135deg,var(--bg1),var(--bg2),var(--bg3)),url("${t.background_image}")`:`linear-gradient(135deg,var(--bg1),var(--bg2),var(--bg3))`;document.body.style.backgroundBlendMode=t.background_image?'overlay,normal':'normal';leftBg.style.backgroundImage=t.background_image?`url("${t.background_image}")`:'none';panelBg.style.backgroundImage=t.panel_background_image?`url("${t.panel_background_image}")`:'none';siteTitle.textContent=t.site_title||'Grand Character Codex & Public Wiki';heroSubtitle.textContent=t.hero_subtitle||'';if(t.logo_image){siteLogo.src=t.logo_image;logoWrap.classList.remove('hidden')}else{siteLogo.removeAttribute('src');logoWrap.classList.add('hidden')}summaryCard.style.display=t.show_story_summary===false?'none':'block';goalCard.style.display=t.show_goal===false?'none':'block';timelineCard.style.display=t.show_timeline===false?'none':'block';inventoryCard.style.display=t.show_inventory===false?'none':'block';skillsCard.style.display=t.show_skills===false?'none':'grid';spellsCard.style.display=t.show_spells===false?'none':'grid';titleCard.style.display=t.show_title_card===false?'none':'block';friendsTabBtn.style.display=t.show_friends===false?'none':'inline-block';petsTabBtn.style.display=t.show_pets===false?'none':'inline-block'}
function renderCompanionPet(){const s=appData.site_settings||{},pets=appData.pets||[];let chosen=null;if(s.active_companion) chosen=pets.find(p=>p.name===s.active_companion);if(!chosen) chosen=pets.find(p=>p.status==='ร่วมเดินทาง'||p.status==='มีชีวิต');if(!chosen||!chosen.image){petWrap.style.display='none';petStageImage.removeAttribute('src');petStageName.textContent='';return}petWrap.style.display='flex';petStageImage.src=chosen.image;petStageName.textContent=chosen.name||'สัตว์เลี้ยง'}
function simpleList(id,items){const t=document.getElementById(id);t.innerHTML='';(items||[]).forEach(i=>{const li=document.createElement('li');li.textContent=i;t.appendChild(li)});if(!(items||[]).length)t.innerHTML='<li>-</li>'}
function timeline(logs){timelineList.innerHTML='';if(!(logs||[]).length){timelineList.innerHTML='<div class="empty">ยังไม่มีบันทึกการผจญภัย</div>';return}logs.forEach(log=>{const d=document.createElement('div');d.className='titem';d.innerHTML=`<div class='tt'></div><div class='td'></div><div class='logText'></div>`;d.querySelector('.tt').textContent=log.title||'-';d.querySelector('.td').textContent=log.date||'-';d.querySelector('.logText').textContent=log.content||'-';if(log.image){const frame=document.createElement('div');frame.className='logFrame';const img=document.createElement('img');img.className='logImg';img.src=log.image;img.alt=log.title||'story image';img.onclick=()=>openLightbox(log.image,`${log.title||'-'} • ${log.date||''}`);frame.appendChild(img);d.appendChild(frame)}timelineList.appendChild(d)})}
function renderGallery(logs){const items=(logs||[]).filter(x=>x&&x.image).slice().reverse();lightboxItems=items;galleryStage.innerHTML='';galleryThumbs.innerHTML='';if(galleryTimer){clearInterval(galleryTimer);galleryTimer=null;}if(!items.length){galleryStage.innerHTML='<div class="empty">ยังไม่มีภาพประกอบเรื่องราว</div>';galleryPrev.disabled=true;galleryNext.disabled=true;return}galleryPrev.disabled=items.length<2;galleryNext.disabled=items.length<2;galleryIndex=((galleryIndex%items.length)+items.length)%items.length;const item=items[galleryIndex];galleryStage.innerHTML=`<img id="galleryImage" alt="story image"><div class="galleryOverlay"><div class="galleryTitle"></div><div class="galleryMeta"></div><div class="galleryDesc"></div></div>`;const img=galleryStage.querySelector('#galleryImage');img.src=item.image;img.onclick=()=>openLightboxByIndex(galleryIndex);galleryStage.querySelector('.galleryTitle').textContent=item.title||'-';galleryStage.querySelector('.galleryMeta').textContent=item.date||'-';galleryStage.querySelector('.galleryDesc').textContent=item.content||'-';items.forEach((g,i)=>{const b=document.createElement('button');b.className='thumbBtn'+(i===galleryIndex?' active':'');b.onclick=()=>{galleryIndex=i;renderGallery(appData.logs)};b.innerHTML=`<img src="${g.image}" alt="thumb">`;galleryThumbs.appendChild(b)});if(items.length>1){galleryTimer=setInterval(()=>{galleryIndex=(galleryIndex+1)%items.length;renderGallery(appData.logs)},5000)}}
function moveGallery(step){const items=(appData?.logs||[]).filter(x=>x&&x.image).slice().reverse();if(!items.length)return;galleryIndex=(galleryIndex+step+items.length)%items.length;renderGallery(appData.logs)}
function getYouTubeID(url) {if(!url) return null; const regExp = /^.*(youtu.be\/|v\/|u\/\w\/|embed\/|watch\?v=|&v=)([^#&?]*).*/; const match = url.match(regExp); return (match && match[2].length === 11) ? match[2] : null;}
function renderVideoGallery(logs) {const vList = document.getElementById('videoGalleryGrid'); if(!vList) return; const items = (logs||[]).filter(x => x && x.video_url).slice().reverse(); if(!items.length) {vList.innerHTML = '<div class="empty" style="grid-column: 1 / -1;">ยังไม่มีวิดีโอเหตุการณ์เด่น</div>'; return;} vList.innerHTML = ''; items.forEach(item => {const yid = getYouTubeID(item.video_url); if(!yid) return; const d = document.createElement('div'); d.className = 'titem'; d.style.padding = '12px'; d.innerHTML = `<div class="video-container"><iframe src="https://www.youtube.com/embed/${yid}" frameborder="0" allowfullscreen></iframe></div><div class="tt" style="margin-top:12px;">${item.title||'-'}</div><div class="td">${item.date||'-'}</div>`; vList.appendChild(d);});}
function openLightbox(src,caption=''){lightboxImg.src=src;lightboxCaption.textContent=caption||'';lightbox.classList.add('open');document.body.style.overflow='hidden'}
function openLightboxByIndex(idx){if(!lightboxItems.length)return;lightboxIndex=((idx%lightboxItems.length)+lightboxItems.length)%lightboxItems.length;const item=lightboxItems[lightboxIndex];openLightbox(item.image,`${item.title||'-'} • ${item.date||''}`)}
function navigateLightbox(step){if(!lightboxItems.length)return;openLightboxByIndex(lightboxIndex+step)}
function forceCloseLightbox(){lightbox.classList.remove('open');lightboxImg.removeAttribute('src');document.body.style.overflow=''}
function closeLightbox(event){if(event.target===lightbox) forceCloseLightbox()}
function applyEditorValues(){const c=appData.character||{};FIELD_KEYS.forEach(k=>{const el=document.getElementById('character_'+k);if(el) el.value=c[k]||''});character_features.value=listToText(c.features||[]);character_skills.value=listToText(c.skills||[]);character_cantrips.value=listToText(c.cantrips||[]);character_prepared_spells.value=listToText(c.prepared_spells||[]);character_inventory.value=listToText(c.inventory||[])}
function collectEditorValues(){appData.character=appData.character||{};const c=appData.character;FIELD_KEYS.forEach(k=>{const el=document.getElementById('character_'+k);if(el) c[k]=el.value});c.features=textToList(character_features.value);c.skills=textToList(character_skills.value);c.cantrips=textToList(character_cantrips.value);c.prepared_spells=textToList(character_prepared_spells.value);c.inventory=textToList(character_inventory.value)}
function renderFriends(){friendsGrid.innerHTML='';const allow=publicEditingEnabled()&&!!(appData.site_settings||{}).public_allow_friend_edit;const friends=appData.friends||[];if(!friends.length){friendsGrid.innerHTML='<div class="empty">ยังไม่มีตัวละครที่รู้จัก</div>';return}friends.forEach((f,i)=>{const d=document.createElement('div');d.className='entry';d.innerHTML=(f.image?`<img src="${f.image}">`:`<div class="empty">ไม่มีภาพ</div>`)+`<div class='name'></div><div class='race'></div>${allow?'<div class="actions"><button>ลบ</button></div>':''}`;d.querySelector('.name').textContent=f.name||'-';d.querySelector('.race').textContent=f.race||'-';if(allow)d.querySelector('button').onclick=()=>removeFriend(i);friendsGrid.appendChild(d)})}
function renderPets(){petsGrid.innerHTML='';const allow=publicEditingEnabled()&&!!(appData.site_settings||{}).public_allow_pet_edit;const pets=appData.pets||[];if(!pets.length){petsGrid.innerHTML='<div class="empty">ยังไม่มีสัตว์เลี้ยง</div>';return}pets.forEach((p,i)=>{const d=document.createElement('div');d.className='entry';d.innerHTML=(p.image?`<img src="${p.image}">`:`<div class="empty">ไม่มีภาพ</div>`)+`<div class='name'></div><div class='race'></div><div class='status'></div>${allow?'<div class="actions"><button>ลบ</button></div>':''}`;d.querySelector('.name').textContent=p.name||'-';d.querySelector('.race').textContent=p.race||'-';d.querySelector('.status').textContent=p.status||'-';if(allow)d.querySelector('button').onclick=()=>removePet(i);petsGrid.appendChild(d)})}
function renderComments() {
    const list = document.getElementById('comments-list');
    list.innerHTML = '';
    const comments = appData.comments || [];
    if (!comments.length) {
        list.innerHTML = '<div class="empty" style="grid-column: 1 / -1;">ยังไม่มีความคิดเห็น มาร่วมแสดงความคิดเห็นคนแรกสิ!</div>';
        return;
    }
    comments.forEach(c => {
        const d = document.createElement('div');
        d.className = 'card';
        d.innerHTML = `<div style='color:var(--primary);font-weight:bold;'>${c.name}</div><div class='small'>${c.date}</div><div style='margin-top:8px'>${c.message}</div>`;
        list.appendChild(d);
    });
}
function applyPermissions(){const s=appData.site_settings||{},on=!!s.public_edit_enabled;btnWikiSave.disabled=!on;btnAddLog.disabled=!on;btnPortraitSave.disabled=!(on&&s.public_allow_portrait_upload);btnPortraitClear.disabled=!(on&&s.public_allow_portrait_upload);btnFriendAdd.disabled=!(on&&s.public_allow_friend_edit);btnPetAdd.disabled=!(on&&s.public_allow_pet_edit);permissionsNote.textContent=on?'โหมดวิกิเปิดอยู่ ผู้เข้าชมสามารถช่วยเพิ่มข้อมูลได้ตามสิทธิ์ที่แอดมินอนุญาต':'แอดมินล็อกการแก้ไขของเว็บไซต์สาธารณะไว้แล้ว หน้านี้จึงแสดงผลอย่างเดียว'}
function renderStats(c){['str','dex','con','int','wis','cha'].forEach(k=>{const el=document.getElementById('stat_'+k);if(el) el.textContent=c[k]||'-'})}
function renderPublicView(){const c=appData.character||{},t=appData.theme||{};applyTheme(t);charName.textContent=c.nickname||c.name||'-';charTitle.textContent=c.title||c.concept||'-';charRace.textContent=c.race||'-';charClass.textContent=[c.class,c.subclass].filter(Boolean).join(' / ')||'-';charHP.textContent=c.hp||'-';charAC.textContent=c.ac||'-';charSpeed.textContent=c.speed||'-';charSummary.textContent=c.story_summary||c.goal||'-';charGoal.textContent=c.goal||'-';charConceptBox.textContent=[c.concept||'-',c.concept_details||''].filter(Boolean).join(' — ');const level=parseLevel(c.level);buildLevelTrack(level);simpleList('skillsList',c.skills||[]);simpleList('cantripsList',c.cantrips||[]);simpleList('preparedList',c.prepared_spells||[]);simpleList('inventoryList',c.inventory||[]);renderStats(c);renderGallery(appData.logs||[]);renderVideoGallery(appData.logs||[]);timeline(appData.logs||[]);setPortrait(c.portrait_data||'');renderFriends();renderPets();renderCompanionPet();renderComments();applyPermissions();applyEditorValues()}
async function loadFresh(){appData=await api('/api/data');renderPublicView();await loadHistory()}
async function loadData(){await loadFresh()}
async function saveAllData(){return await api('/api/save',{method:'POST',body:JSON.stringify(appData)})}
async function saveWikiEdits(){if(!publicEditingEnabled())return;collectEditorValues();const r=await saveAllData();if(r.ok){await loadFresh();alert('บันทึกการแก้ไขเรียบร้อยแล้ว และรีโหลดค่าจริงจากระบบแล้ว')}else alert(r.message||'บันทึกไม่สำเร็จ')}
async function savePortraitData(dataUrl){return await api('/api/portrait',{method:'POST',body:JSON.stringify({portrait_data:dataUrl})})}
async function uploadPortrait(){if(!publicEditingEnabled()||!(appData.site_settings||{}).public_allow_portrait_upload)return;const f=portraitFile.files[0];if(!f){alert('กรุณาเลือกไฟล์ภาพก่อน');return}const rd=new FileReader();rd.onload=async e=>{const r=await savePortraitData(e.target.result);if(r.ok){await loadFresh();portraitFile.value='';alert('บันทึกภาพตัวละครเรียบร้อยแล้ว')}else alert(r.message||'บันทึกภาพไม่สำเร็จ')};rd.readAsDataURL(f)}
async function clearPortrait(){if(!publicEditingEnabled()||!(appData.site_settings||{}).public_allow_portrait_upload)return;const r=await savePortraitData('');if(r.ok){await loadFresh();portraitFile.value='';alert('ลบภาพตัวละครเรียบร้อยแล้ว')}else alert(r.message||'ลบภาพไม่สำเร็จ')}
async function addPublicLog(){if(!publicEditingEnabled())return;const title=newLogTitle.value.trim(),date=newLogDate.value.trim()||new Date().toLocaleString('th-TH'),content=newLogContent.value.trim(),video_url=document.getElementById('newLogVideo').value.trim(),file=newLogImage.files[0];if(!title&&!content){alert('กรุณาใส่หัวข้อหรือรายละเอียดบันทึก');return}const apply=async(imageData)=>{appData.logs=appData.logs||[];appData.logs.unshift({title:title||'บันทึกใหม่',date,content,image:imageData||'',video_url});const r=await saveAllData();if(r.ok){await loadFresh();newLogTitle.value='';newLogDate.value='';newLogContent.value='';document.getElementById('newLogVideo').value='';newLogImage.value='';alert('เพิ่มบันทึกการผจญภัยแล้ว')}else alert(r.message||'เพิ่มบันทึกไม่สำเร็จ')};if(file){const rd=new FileReader();rd.onload=async e=>apply(e.target.result);rd.readAsDataURL(file)}else await apply('')}
async function saveFriends(){return await api('/api/friends',{method:'POST',body:JSON.stringify({friends:appData.friends||[]})})}
async function addFriend(){if(!publicEditingEnabled()||!(appData.site_settings||{}).public_allow_friend_edit)return;const name=friendName.value.trim(),race=friendRace.value.trim(),file=friendImage.files[0];if(!name){alert('กรุณาใส่ชื่อเพื่อน');return}const apply=async img=>{appData.friends=appData.friends||[];appData.friends.push({name,race,image:img||''});const r=await saveFriends();if(r.ok){await loadFresh();friendName.value='';friendRace.value='';friendImage.value='';alert('เพิ่มเพื่อนเรียบร้อยแล้ว')}else alert(r.message||'เพิ่มเพื่อนไม่สำเร็จ')};if(file){const rd=new FileReader();rd.onload=async e=>apply(e.target.result);rd.readAsDataURL(file)}else await apply('')}
async function removeFriend(i){if(!publicEditingEnabled()||!(appData.site_settings||{}).public_allow_friend_edit)return;if(!confirm('ต้องการลบเพื่อนคนนี้ใช่หรือไม่'))return;appData.friends.splice(i,1);const r=await saveFriends();if(r.ok){await loadFresh()}else alert(r.message||'ลบเพื่อนไม่สำเร็จ')}
async function savePets(){return await api('/api/pets',{method:'POST',body:JSON.stringify({pets:appData.pets||[]})})}
async function addPet(){if(!publicEditingEnabled()||!(appData.site_settings||{}).public_allow_pet_edit)return;const name=petName.value.trim(),race=petRace.value.trim(),status=petStatus.value,file=petImage.files[0];if(!name){alert('กรุณาใส่ชื่อสัตว์เลี้ยง');return}const apply=async img=>{appData.pets=appData.pets||[];appData.pets.push({name,race,status,image:img||''});const r=await savePets();if(r.ok){await loadFresh();petName.value='';petRace.value='';petStatus.value='ร่วมเดินทาง';petImage.value='';alert('เพิ่มสัตว์เลี้ยงเรียบร้อยแล้ว')}else alert(r.message||'เพิ่มสัตว์เลี้ยงไม่สำเร็จ')};if(file){const rd=new FileReader();rd.onload=async e=>apply(e.target.result);rd.readAsDataURL(file)}else await apply('')}
async function removePet(i){if(!publicEditingEnabled()||!(appData.site_settings||{}).public_allow_pet_edit)return;if(!confirm('ต้องการลบสัตว์เลี้ยงตัวนี้ใช่หรือไม่'))return;appData.pets.splice(i,1);const r=await savePets();if(r.ok){await loadFresh()}else alert(r.message||'ลบสัตว์เลี้ยงไม่สำเร็จ')}
async function loadHistory(){historyList.innerHTML='';const items=await api('/api/history');if(!items.length){historyList.innerHTML='<div class="empty">ยังไม่มีประวัติการแก้ไข</div>';return}const canRevert=publicEditingEnabled();items.forEach(item=>{const d=document.createElement('div');d.className='card';d.innerHTML=`<div><b>${item.modified}</b></div><div class='small'>${item.filename}</div><div class='actions'><button ${canRevert?'':'disabled'}>ย้อนกลับเวอร์ชันนี้</button></div>`;if(canRevert)d.querySelector('button').onclick=async()=>{if(!confirm('ต้องการย้อนกลับไปใช้เวอร์ชันนี้ใช่หรือไม่'))return;const r=await api('/api/restore',{method:'POST',body:JSON.stringify({filename:item.filename})});if(r.ok){await loadFresh();alert('ย้อนกลับข้อมูลเรียบร้อยแล้ว')}else alert(r.message||'ย้อนกลับไม่สำเร็จ')};historyList.appendChild(d)})}
async function submitComment() {
    let name = document.getElementById('c-name').value.trim() || 'ผู้เยี่ยมชม';
    let msg = document.getElementById('c-msg').value.trim();
    if(!msg) return alert('กรุณาพิมพ์ข้อความ');
    const r = await api('/api/comment', { method:'POST', body:JSON.stringify({name: name, message: msg})});
    if(r.ok) {
        alert('ส่งความคิดเห็นสำเร็จ!');
        document.getElementById('c-msg').value = '';
        loadFresh();
    }
}
async function submitContact() {
    let email = document.getElementById('m-email').value.trim() || '-';
    let msg = document.getElementById('m-msg').value.trim();
    if(!msg) return alert('กรุณาพิมพ์ข้อความ');
    const r = await api('/api/contact', { method:'POST', body:JSON.stringify({email: email, message: msg})});
    if(r.ok) {
        alert('ส่งข้อความถึงแอดมินสำเร็จ!');
        document.getElementById('m-email').value = '';
        document.getElementById('m-msg').value = '';
    }
}

// ระบบตรวจสอบการอัปเดตเบื้องหลังสำหรับ PUBLIC VIEW
setInterval(async () => {
    try {
        const r = await fetch('/api/last_update');
        const j = await r.json();
        if(j.updated_at && appData && j.updated_at !== appData.updated_at) {
            document.getElementById('updateAlert').classList.add('show');
        }
    } catch(e) {}
}, 8000);

function startRealtimeClock() {
    function updateClock() {
        const el = document.getElementById('realtimeClock');
        if (!el) return;
        const now = new Date();
        const options = {
            timeZone: 'Asia/Bangkok',
            year: 'numeric',
            month: 'long',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit',
            hour12: false
        };
        let timeString = now.toLocaleDateString('th-TH', options).replace('เวลา ', '');
        el.textContent = timeString;
    }
    updateClock();
    setInterval(updateClock, 1000);
}

function initParticles(){const canvas=particleCanvas,ctx=canvas.getContext('2d');let w,h,p=[];function resize(){w=canvas.width=window.innerWidth;h=canvas.height=window.innerHeight;p=Array.from({length:Math.min(80,Math.floor(w/22))},()=>({x:Math.random()*w,y:Math.random()*h,r:Math.random()*2.2+0.6,vx:(Math.random()-.5)*.18,vy:Math.random()*-.35-.08,a:Math.random()*.6+.15}))}function draw(){ctx.clearRect(0,0,w,h);for(const o of p){o.x+=o.vx;o.y+=o.vy;if(o.y<-10)o.y=h+10;if(o.x<-10)o.x=w+10;if(o.x>w+10)o.x=-10;ctx.beginPath();ctx.fillStyle=`rgba(255,240,190,${o.a})`;ctx.arc(o.x,o.y,o.r,0,Math.PI*2);ctx.fill()}requestAnimationFrame(draw)}resize();window.addEventListener('resize',resize);draw()} 

window.addEventListener('DOMContentLoaded',()=>{
    initParticles();
    loadData();
    startRealtimeClock();
    document.addEventListener('keydown',e=>{
        if(e.key==='Escape') forceCloseLightbox();
        if(e.key==='ArrowLeft'&&lightbox.classList.contains('open')) navigateLightbox(-1);
        if(e.key==='ArrowRight'&&lightbox.classList.contains('open')) navigateLightbox(1);
    });
});
</script></body></html>"""

ADMIN_LOGIN_HTML = """<!doctype html><html lang='th'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Admin Login</title><style>body{margin:0;font-family:Segoe UI,Tahoma,sans-serif;color:#eef3fb;background:linear-gradient(135deg,#07111d 0%,#10223a 40%,#0b1730 100%);min-height:100vh;display:flex;align-items:center;justify-content:center;padding:24px}.card{width:min(560px,100%);background:rgba(8,22,38,.94);border:1px solid rgba(242,213,144,.36);border-radius:26px;padding:28px}input{width:100%;padding:12px 14px;border-radius:14px;background:#0d1b2c;color:#dce7f8;border:1px solid rgba(242,213,144,.35);font:inherit}button{margin-top:16px;width:100%;padding:12px 16px;border-radius:14px;border:1px solid rgba(242,213,144,.5);background:linear-gradient(180deg,#1b4069,#102942);color:#fff0ca;font-weight:800;cursor:pointer}.err{margin-top:12px;color:#ffb8b8;min-height:24px}</style></head><body><div class='card'><h1>Admin Login</h1><input type='password' id='password' placeholder='กรอกรหัสผ่าน'><button onclick='login()'>เข้าสู่ระบบแอดมิน</button><div class='err' id='err'></div></div><script>async function login(){const res=await fetch('/api/admin/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({password:document.getElementById('password').value}),credentials:'same-origin'});const data=await res.json();if(data.ok){location.href='/admin'}else{document.getElementById('err').textContent=data.message||'เข้าสู่ระบบไม่สำเร็จ'}}</script></body></html>"""

ADMIN_HTML = """<!doctype html><html lang='th'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Admin Command Center</title>
<style>
:root{--bg1:#07111d;--bg2:#102448;--bg3:#0c1f39;--primary:#f2d590;--secondary:#ff8cd0;--danger:#ff6b6b}
*{box-sizing:border-box} body{margin:0;font-family:'Segoe UI',Tahoma,sans-serif;color:#f5f8ff;background:linear-gradient(135deg,var(--bg1),var(--bg2),var(--bg3));min-height:100vh;background-attachment:fixed;}
.particleCanvas{position:fixed;inset:0;pointer-events:none;z-index:0;opacity:0.6;}
.layout{display:flex;min-height:100vh;position:relative;z-index:1;}
.sidebar{width:280px;background:rgba(10,23,42,0.9);border-right:1px solid rgba(242,213,144,0.2);backdrop-filter:blur(10px);display:flex;flex-direction:column;padding:24px 16px;}
.sidebar-title{color:var(--primary);font-size:1.4rem;font-weight:900;text-align:center;margin-bottom:30px;line-height:1.3;text-shadow:0 0 10px rgba(242,213,144,0.2);}
.nav-item{padding:12px 16px;border-radius:12px;color:#c8d8f6;cursor:pointer;margin-bottom:8px;font-weight:bold;transition:0.2s;}
.nav-item:hover{background:rgba(255,255,255,0.05);}
.nav-item.active{background:linear-gradient(90deg,var(--secondary),#845dff);color:#fff;box-shadow:0 0 15px rgba(255,140,208,0.3);}
.main-content{flex:1;padding:30px;overflow-y:auto;height:100vh;}
.header-bar{display:flex;justify-content:space-between;align-items:center;margin-bottom:24px;background:rgba(18,39,70,0.8);padding:16px 24px;border-radius:16px;border:1px solid rgba(242,213,144,0.15);backdrop-filter:blur(10px);}
.section{display:none;animation:fadeIn 0.3s;} .section.active{display:block;}
@keyframes fadeIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:translateY(0)}}
.card{background:linear-gradient(180deg, rgba(18,39,70,.9), rgba(10,23,42,.9));border:1px solid rgba(242,213,144,.2);border-radius:20px;padding:24px;margin-bottom:20px;box-shadow:0 10px 30px rgba(0,0,0,0.3);backdrop-filter:blur(10px);}
.card h2{margin-top:0;color:var(--primary);border-bottom:1px solid rgba(242,213,144,0.2);padding-bottom:12px;margin-bottom:20px;}
input,textarea,select{width:100%;background:#0a1320;color:#f5f8ff;border:1px solid rgba(242,213,144,.3);border-radius:12px;padding:12px;font:inherit;margin-bottom:16px;transition:0.2s;}
input:focus,textarea:focus{outline:none;border-color:var(--secondary);box-shadow:0 0 10px rgba(255,140,208,0.2);}
input[type=color]{height:50px;padding:4px;} textarea{min-height:120px;resize:vertical;}
.btn{background:linear-gradient(180deg,#1d4c80,#153153);color:#f2d590;border:1px solid rgba(242,213,144,.4);padding:10px 20px;border-radius:12px;cursor:pointer;font-weight:bold;transition:0.2s;display:inline-block;}
.btn:hover{background:linear-gradient(180deg,#245e9e,#1b3e69);color:#fff;}
.btn.danger{background:linear-gradient(180deg,#962e2e,#6b1e1e);color:#ffb8b8;border-color:rgba(255,107,107,0.4);}
.btn.danger:hover{background:linear-gradient(180deg,#b83838,#8a2626);}
.grid2,.grid3,.grid4{display:grid;gap:16px;} .grid2{grid-template-columns:1fr 1fr;} .grid3{grid-template-columns:1fr 1fr 1fr;} .grid4{grid-template-columns:repeat(4,1fr);}
.status-badge{background:rgba(242,213,144,0.1);color:var(--primary);padding:8px 16px;border-radius:999px;font-weight:bold;border:1px solid rgba(242,213,144,0.3);}
.list-item{background:rgba(0,0,0,0.2);border:1px solid rgba(255,255,255,0.05);padding:16px;border-radius:16px;margin-bottom:12px;display:flex;justify-content:space-between;align-items:center;}
.list-item-content{flex:1;margin-right:16px;}
.preview{max-width:200px;max-height:150px;border-radius:12px;border:1px solid rgba(242,213,144,0.2);margin-top:8px;}
label{display:block;margin-bottom:8px;color:#c8d8f6;font-size:0.95rem;font-weight:bold;}
.small{font-size:0.85rem;color:#a3b8dd;}
@media (max-width:900px){.layout{flex-direction:column;} .sidebar{width:100%;border-right:none;border-bottom:1px solid rgba(242,213,144,0.2);padding:16px;} .grid2,.grid3,.grid4{grid-template-columns:1fr;}}

/* Admin Photo Grid Styles */
.admin-photo-grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(220px, 1fr)); gap:16px; }
.admin-card { background:linear-gradient(180deg, #122746, #0a172a); border:1px solid rgba(242,213,144,0.2); border-radius:16px; padding:16px; text-align:center; display:flex; flex-direction:column; justify-content:space-between; }
.admin-card img { width:100%; aspect-ratio:1/1; object-fit:cover; border-radius:12px; background:#0a1320; border:1px solid rgba(255,255,255,0.1); margin-bottom:12px; }
.admin-card.log-card img { aspect-ratio:16/9; }
.admin-card h3 { color:var(--primary); margin:0 0 6px 0; font-size:1.1rem; }
.admin-card p { color:#c8d8f6; font-size:0.9rem; margin:0 0 12px 0; line-height:1.4; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }

/* Modal Styles */
.modal-overlay { position:fixed; inset:0; background:rgba(0,0,0,0.8); z-index:100; display:none; align-items:center; justify-content:center; backdrop-filter:blur(5px); }
.modal-overlay.active { display:flex; }
.modal-box { background:linear-gradient(180deg, #122746, #0a172a); border:1px solid var(--primary); border-radius:16px; width:90%; max-width:600px; padding:24px; box-shadow:0 20px 40px rgba(0,0,0,0.5); max-height:90vh; overflow-y:auto; }
.modal-box h2 { margin-top:0; color:var(--primary); border-bottom:1px solid rgba(242,213,144,0.2); padding-bottom:12px; margin-bottom:16px; }

/* Sync Warning Banner */
#syncWarning { display:none; position:fixed; top:0; left:0; right:0; background:linear-gradient(90deg, #d32f2f, #b71c1c); color:#fff; z-index:9999; text-align:center; padding:16px; font-weight:bold; font-size:1.1rem; box-shadow:0 4px 15px rgba(0,0,0,0.5); border-bottom:3px solid #ff5252; animation: slideDown 0.3s ease-out; }
@keyframes slideDown { from { top:-100px; } to { top:0; } }
</style>
</head>
<body>

<div id="syncWarning"></div>

<canvas id='particleCanvas' class='particleCanvas'></canvas>
<div class='layout'>
    <div class='sidebar'>
        <div class='sidebar-title'>Admin<br>Command Center</div>
        <div class='nav-item active' onclick="showSection('dashboard',this)">📊 แดชบอร์ด</div>
        <div class='nav-item' onclick="showSection('character',this)">👤 ข้อมูลตัวละคร & ภาพ</div>
        <div class='nav-item' onclick="showSection('content-manager',this)">📂 จัดการเนื้อหา & รูปภาพ</div>
        <div class='nav-item' onclick="showSection('inbox',this)">📥 กล่องข้อความ (Inbox)</div>
        <div class='nav-item' onclick="showSection('design',this)">🎨 ตกแต่งเว็บไซต์</div>
        <div class='nav-item' onclick="showSection('system',this)">⚙️ ตั้งค่าระบบ</div>
        <div class='nav-item' onclick="showSection('notes',this)">📝 บันทึกอิสระ</div>
        <div style="flex:1"></div>
        <div class='card' style="padding:16px; margin-bottom:0; background:rgba(0,0,0,0.3)">
            <a href='/' target='_blank' style='color:var(--primary);text-decoration:none;display:block;margin-bottom:8px;'>🌐 เปิด Portal</a>
            <a href='/public' target='_blank' style='color:var(--primary);text-decoration:none;display:block;'>📖 เปิดเว็บสาธารณะ</a>
        </div>
    </div>
    
    <div class='main-content'>
        <div class='header-bar'>
            <div>สถานะ: <span id='statusBox' class='status-badge'>กำลังโหลด...</span></div>
            <div style='display:flex;gap:10px;'>
                <button class='btn' onclick='saveAll()'>💾 บันทึกข้อมูลทั้งหมด</button>
                <button class='btn danger' onclick='logoutAdmin()'>🚪 ออกจากระบบ</button>
            </div>
        </div>

        <div id='dashboard' class='section active'>
            <div class='grid2'>
                <div class='card'>
                    <h2>สรุประบบ</h2>
                    <div id='dashboardSummary' style="line-height:2;"></div>
                    <div style="margin-top:10px;" class="small">อัปเดตล่าสุด: <span id='updatedAt'>-</span></div>
                </div>
                <div class='card'>
                    <h2>ตั้งค่าสัตว์เลี้ยงตัวโปรด (Active)</h2>
                    <select id='active_companion'></select>
                </div>
            </div>
            <div class='card'>
                <h2>เพิ่มบันทึกการผจญภัยด่วน</h2>
                <div class='grid2'>
                    <div><label>ชื่อตอน</label><input id='admin_newLogTitle' placeholder='ชื่อเหตุการณ์'></div>
                    <div><label>วันที่</label><input id='admin_newLogDate' placeholder='วันที่ / สถานะ'></div>
                </div>
                <label>รายละเอียด</label><textarea id='admin_newLogContent'></textarea>
                <div class='grid2'>
                    <div><label>ลิงก์ YouTube (ไม่ใส่ก็ได้)</label><input id='admin_newLogVideo' placeholder='https://...'></div>
                    <div><label>ภาพประกอบ</label><input type='file' id='admin_newLogImage' accept='image/*,.gif'></div>
                </div>
                <button class='btn' onclick='addLog()' style="width:100%; margin-top:10px;">เพิ่มบันทึก</button>
            </div>
        </div>

        <div id='character' class='section'>
            <div class='card'>
                <h2>🖼️ ภาพตัวละครประจำวิกิ (Portrait)</h2>
                <div class='grid2' style="align-items:center;">
                    <div style="text-align:center; background:#0a1320; padding:16px; border-radius:12px; border:1px solid rgba(242,213,144,.3);">
                        <img id="admin_portrait_preview" style="max-width:100%; max-height:300px; border-radius:8px; display:none; margin:0 auto;">
                        <div id="admin_portrait_empty" style="color:#888; padding:40px 0;">ยังไม่มีภาพตัวละคร</div>
                    </div>
                    <div>
                        <label>อัปโหลดภาพตัวละครใหม่ (ผู้เข้าชมจะเห็นทันที)</label>
                        <input type="file" id="admin_portrait_file" accept="image/*,.gif">
                        <div style="display:flex; gap:10px; margin-top:10px;">
                            <button class="btn" onclick="uploadAdminPortrait()">💾 บันทึกภาพนี้</button>
                            <button class="btn danger" onclick="removeAdminPortrait()">🗑️ ลบภาพทิ้ง</button>
                        </div>
                    </div>
                </div>
            </div>

            <div class='card'>
                <h2>ข้อมูลทั่วไป</h2>
                <div class='grid3'>
                    <div><label>ชื่อเต็ม</label><input id='character_name'></div>
                    <div><label>ชื่อที่แสดง</label><input id='character_nickname'></div>
                    <div><label>ฉายา</label><input id='character_title'></div>
                    <div><label>เผ่าพันธุ์</label><input id='character_race'></div>
                    <div><label>คลาส</label><input id='character_class'></div>
                    <div><label>เลเวล</label><input id='character_level'></div>
                </div>
                <div class='grid2'>
                    <div><label>สำนักเวท / สายย่อย</label><input id='character_subclass'></div>
                    <div><label>คอนเซปต์</label><input id='character_concept'></div>
                </div>
                <label>รายละเอียดคอนเซปต์</label><textarea id='character_concept_details'></textarea>
            </div>
            <div class='card'>
                <h2>สเตตัส & สัมภาระ</h2>
                <div class='grid3'>
                    <div><label>HP</label><input id='character_hp'></div>
                    <div><label>MP</label><input id='character_mp'></div>
                    <div><label>AC</label><input id='character_ac'></div>
                    <div><label>Speed</label><input id='character_speed'></div>
                    <div><label>Spell Attack</label><input id='character_spell_attack'></div>
                    <div><label>Spell Save DC</label><input id='character_spell_save_dc'></div>
                </div>
                <div class='grid2'>
                    <div><label>ความสามารถ (Features)</label><textarea id='character_features'></textarea></div>
                    <div><label>ทักษะ (Skills)</label><textarea id='character_skills'></textarea></div>
                    <div><label>Cantrips</label><textarea id='character_cantrips'></textarea></div>
                    <div><label>Prepared Spells</label><textarea id='character_prepared_spells'></textarea></div>
                </div>
                <label>Inventory</label><textarea id='character_inventory'></textarea>
            </div>
            <div class='card'>
                <h2>เนื้อเรื่อง</h2>
                <label>ปูมหลัง</label><textarea id='character_backstory'></textarea>
                <label>เรื่องย่อ</label><textarea id='character_story_summary'></textarea>
                <label>เป้าหมาย</label><textarea id='character_goal'></textarea>
            </div>
        </div>

        <div id='content-manager' class='section'>
            <div class='card'>
                <h2>📖 จัดการไทม์ไลน์ (Logs) & รูปภาพประกอบตอน</h2>
                <div class='small' style='margin-bottom:16px;'>ตรวจสอบ แก้ไขข้อความ ลิงก์ยูทูป หรือเปลี่ยนรูปภาพในเนื้อเรื่องที่ผู้เข้าชมเพิ่มเข้ามา</div>
                <div id='admin-logs-list' class='admin-photo-grid'></div>
            </div>
            
            <div class='card'>
                <h2>👥 จัดการเพื่อน (Friends)</h2>
                <div class='small' style='margin-bottom:16px;'>แก้ไขข้อมูลและเปลี่ยนรูปภาพตัวละครเพื่อน</div>
                <div id='admin-friends-list' class='admin-photo-grid'></div>
            </div>

            <div class='card'>
                <h2>🐾 จัดการสัตว์เลี้ยง (Pets)</h2>
                <div class='small' style='margin-bottom:16px;'>แก้ไขข้อมูลและเปลี่ยนรูปภาพสัตว์เลี้ยง</div>
                <div id='admin-pets-list' class='admin-photo-grid'></div>
            </div>
        </div>

        <div id='inbox' class='section'>
            <div class='grid2'>
                <div class='card'>
                    <h2>💬 ความคิดเห็น (Comments)</h2>
                    <div id='admin-comments'></div>
                </div>
                <div class='card'>
                    <h2>✉️ ข้อความติดต่อแอดมิน (Contact)</h2>
                    <div id='admin-contact'></div>
                </div>
            </div>
        </div>

        <div id='design' class='section'>
            <div class='card'>
                <h2>ธีมและข้อความหลัก</h2>
                <div class='grid2'>
                    <div><label>ชื่อเว็บไซต์</label><input id='theme_site_title'></div>
                    <div><label>คำอธิบายหัวเว็บ</label><input id='theme_hero_subtitle'></div>
                    <div><label>ฉายาระดับตำนาน</label><input id='theme_rarity_label'></div>
                    <div><label>คำจารึกหน้าแรก</label><input id='theme_opening_quote'></div>
                </div>
                <div class='grid4'>
                    <div><label>สีพื้นหลัง 1</label><input type='color' id='theme_bg_gradient_start'></div>
                    <div><label>สีพื้นหลัง 2</label><input type='color' id='theme_bg_gradient_mid'></div>
                    <div><label>สีพื้นหลัง 3</label><input type='color' id='theme_bg_gradient_end'></div>
                    <div><label>สีตัวอักษรหลัก</label><input type='color' id='theme_text_main'></div>
                </div>
                <div class='grid3'>
                    <div><label>สีหลัก (Primary)</label><input type='color' id='theme_accent_primary'></div>
                    <div><label>สีรอง (Secondary)</label><input type='color' id='theme_accent_secondary'></div>
                    <div><label>สีไฮไลต์ (Tertiary)</label><input type='color' id='theme_accent_tertiary'></div>
                </div>
            </div>
            <div class='card'>
                <h2>อัปโหลดรูปภาพตกแต่ง</h2>
                <div class='grid2'>
                    <div>
                        <label>พื้นหลังเว็บไซต์</label>
                        <input type='file' id='theme_background_image_file' accept='image/*,.gif'>
                        <button class='btn' onclick="uploadThemeImage('background_image','theme_background_image_file')">บันทึก</button> <button class='btn danger' onclick="clearThemeImage('background_image')">ลบ</button>
                        <br><img id='preview_background_image' class='preview hidden'>
                    </div>
                    <div>
                        <label>ภาพพื้นหลังแผงข้อมูล</label>
                        <input type='file' id='theme_panel_background_image_file' accept='image/*,.gif'>
                        <button class='btn' onclick="uploadThemeImage('panel_background_image','theme_panel_background_image_file')">บันทึก</button> <button class='btn danger' onclick="clearThemeImage('panel_background_image')">ลบ</button>
                        <br><img id='preview_panel_background_image' class='preview hidden'>
                    </div>
                    <div>
                        <label>โลโก้เว็บไซต์</label>
                        <input type='file' id='theme_logo_image_file' accept='image/*,.gif'>
                        <button class='btn' onclick="uploadThemeImage('logo_image','theme_logo_image_file')">บันทึก</button> <button class='btn danger' onclick="clearThemeImage('logo_image')">ลบ</button>
                        <br><img id='preview_logo_image' class='preview hidden'>
                    </div>
                </div>
            </div>
            <div class='card'>
                <h2>การแสดงผลหน้าเว็บ</h2>
                <div class='grid3'>
                    <label><input type='checkbox' id='theme_show_title_card'> แสดงการ์ดหน้าแรก (Title Card)</label>
                    <label><input type='checkbox' id='theme_show_story_summary'> แสดงเรื่องย่อ</label>
                    <label><input type='checkbox' id='theme_show_gallery'> แสดงแกลเลอรี</label>
                    <label><input type='checkbox' id='theme_show_timeline'> แสดงไทม์ไลน์</label>
                    <label><input type='checkbox' id='theme_show_friends'> แสดงแท็บเพื่อน</label>
                    <label><input type='checkbox' id='theme_show_pets'> แสดงแท็บสัตว์เลี้ยง</label>
                    <label><input type='checkbox' id='theme_show_inventory'> แสดงอุปกรณ์</label>
                    <label><input type='checkbox' id='theme_show_spells'> แสดงคาถา</label>
                    <label><input type='checkbox' id='theme_show_skills'> แสดงทักษะ</label>
                    <label><input type='checkbox' id='theme_show_goal'> แสดงเป้าหมาย</label>
                </div>
            </div>
        </div>

        <div id='system' class='section'>
            <div class='card'>
                <h2>สิทธิ์ผู้เยี่ยมชม (สาธารณะ)</h2>
                <label><input type='checkbox' id='toggle_public_edit_enabled'> เปิดระบบวิกิให้แก้ไขข้อมูลตัวละครและไทม์ไลน์ได้</label>
                <label><input type='checkbox' id='toggle_public_portrait'> อนุญาตให้อัปโหลดภาพตัวละครประจำวิกิ</label>
                <label><input type='checkbox' id='toggle_public_friend'> อนุญาตให้สาธารณะเพิ่ม/ลบเพื่อนได้</label>
                <label><input type='checkbox' id='toggle_public_pet'> อนุญาตให้สาธารณะเพิ่ม/ลบสัตว์เลี้ยงได้</label>
            </div>
            <div class='card'>
                <h2>ความปลอดภัย</h2>
                <div class='grid2'>
                    <div>
                        <label>รหัสผ่านปัจจุบัน</label><input type='password' id='current_admin_password'>
                        <label>รหัสผ่านใหม่</label><input type='password' id='new_admin_password'>
                        <button class='btn' onclick='changeAdminPassword()'>เปลี่ยนรหัสผ่าน</button>
                    </div>
                    <div>
                        <label>Recovery Code ใหม่</label><input id='new_recovery_code'>
                        <button class='btn' onclick='changeRecoveryCode()'>เปลี่ยน Recovery Code</button>
                    </div>
                </div>
            </div>
            <div class='card'>
                <h2>เครื่องมือระบบ</h2>
                <button class='btn' onclick='exportJson()'>📥 ดาวน์โหลด Backup (JSON)</button>
                <button class='btn danger' onclick='resetToDefault()'>⚠️ รีเซ็ตข้อมูลเป็นค่าเริ่มต้น</button>
            </div>
            <div class='card'>
                <h2>ประวัติการบันทึกข้อมูลย้อนหลัง</h2>
                <div class='small' style='margin-bottom:16px;'>ระบบจะ Backup อัตโนมัติเมื่อมีการบันทึก แอดมินสามารถลบไฟล์ขยะหรือย้อนกลับข้อมูลได้ที่นี่</div>
                <div id='historyList'></div>
            </div>
        </div>

        <div id='notes' class='section'>
            <div class='card'>
                <h2>บันทึกอิสระ (สำหรับแอดมิน)</h2>
                <textarea id='free_notes' style='min-height:500px' placeholder="พิมพ์บันทึกลับส่วนตัว หรือข้อมูลแคมเปญต่างๆ..."></textarea>
            </div>
        </div>
    </div>
</div>

<div id="editLogModal" class="modal-overlay">
    <div class="modal-box">
        <h2>✏️ แก้ไขบันทึกเนื้อเรื่องและภาพประกอบ</h2>
        <label>ชื่อตอน</label><input id="edit_log_title">
        <label>วันที่</label><input id="edit_log_date">
        <label>รายละเอียด</label><textarea id="edit_log_content"></textarea>
        <label>ลิงก์ YouTube</label><input id="edit_log_video" placeholder="https://...">
        <label>อัปโหลดภาพใหม่ (ถ้าต้องการเปลี่ยน)</label>
        <input type="file" id="edit_log_image" accept="image/*,.gif">
        
        <div style="margin-top:8px; margin-bottom:16px; background:rgba(0,0,0,0.2); padding:12px; border-radius:8px;">
            <span class="small" style="font-weight:bold; color:var(--primary);">ภาพปัจจุบัน:</span><br>
            <img id="edit_log_preview" style="max-height:120px; border-radius:8px; display:none; margin-top:8px;">
            <div id="edit_log_no_image" class="small" style="display:none; margin-top:8px; color:#888;">ไม่มีรูปภาพ</div>
            <button class="btn danger" id="btn_remove_log_img" style="padding:6px 12px; font-size:0.8rem; margin-top:8px;" onclick="removeEditLogImage()">🗑️ ลบภาพนี้ทิ้ง</button>
        </div>
        
        <div style="display:flex; gap:10px; justify-content:flex-end; margin-top:20px;">
            <button class="btn" style="background:transparent; border:1px solid #888; color:#ccc;" onclick="closeModal('editLogModal')">ยกเลิก</button>
            <button class="btn" onclick="saveEditLog()">💾 บันทึก</button>
        </div>
    </div>
</div>

<div id="editFriendModal" class="modal-overlay">
    <div class="modal-box">
        <h2>👥 แก้ไขข้อมูลและรูปเพื่อน</h2>
        <label>ชื่อเพื่อน</label><input id="edit_friend_name">
        <label>เผ่าพันธุ์</label><input id="edit_friend_race">
        <label>อัปโหลดรูปเพื่อนใหม่ (ถ้าต้องการเปลี่ยน)</label>
        <input type="file" id="edit_friend_image" accept="image/*,.gif">
        
        <div style="margin-top:8px; margin-bottom:16px; background:rgba(0,0,0,0.2); padding:12px; border-radius:8px;">
            <span class="small" style="font-weight:bold; color:var(--primary);">ภาพปัจจุบัน:</span><br>
            <img id="edit_friend_preview" style="max-height:120px; border-radius:8px; display:none; margin-top:8px;">
            <div id="edit_friend_no_image" class="small" style="display:none; margin-top:8px; color:#888;">ไม่มีรูปภาพ</div>
            <button class="btn danger" id="btn_remove_friend_img" style="padding:6px 12px; font-size:0.8rem; margin-top:8px;" onclick="removeEditFriendImage()">🗑️ ลบภาพนี้ทิ้ง</button>
        </div>
        
        <div style="display:flex; gap:10px; justify-content:flex-end; margin-top:20px;">
            <button class="btn" style="background:transparent; border:1px solid #888; color:#ccc;" onclick="closeModal('editFriendModal')">ยกเลิก</button>
            <button class="btn" onclick="saveEditFriend()">💾 บันทึก</button>
        </div>
    </div>
</div>

<div id="editPetModal" class="modal-overlay">
    <div class="modal-box">
        <h2>🐾 แก้ไขข้อมูลและรูปสัตว์เลี้ยง</h2>
        <label>ชื่อสัตว์เลี้ยง</label><input id="edit_pet_name">
        <label>เผ่าพันธุ์</label><input id="edit_pet_race">
        <label>สถานะ</label>
        <select id='edit_pet_status'><option>ร่วมเดินทาง</option><option>มีชีวิต</option><option>เสียชีวิต</option><option>แยกทาง</option></select>
        <label>อัปโหลดรูปสัตว์เลี้ยงใหม่ (ถ้าต้องการเปลี่ยน)</label>
        <input type="file" id="edit_pet_image" accept="image/*,.gif">
        
        <div style="margin-top:8px; margin-bottom:16px; background:rgba(0,0,0,0.2); padding:12px; border-radius:8px;">
            <span class="small" style="font-weight:bold; color:var(--primary);">ภาพปัจจุบัน:</span><br>
            <img id="edit_pet_preview" style="max-height:120px; border-radius:8px; display:none; margin-top:8px;">
            <div id="edit_pet_no_image" class="small" style="display:none; margin-top:8px; color:#888;">ไม่มีรูปภาพ</div>
            <button class="btn danger" id="btn_remove_pet_img" style="padding:6px 12px; font-size:0.8rem; margin-top:8px;" onclick="removeEditPetImage()">🗑️ ลบภาพนี้ทิ้ง</button>
        </div>
        
        <div style="display:flex; gap:10px; justify-content:flex-end; margin-top:20px;">
            <button class="btn" style="background:transparent; border:1px solid #888; color:#ccc;" onclick="closeModal('editPetModal')">ยกเลิก</button>
            <button class="btn" onclick="saveEditPet()">💾 บันทึก</button>
        </div>
    </div>
</div>

<script>
let appData=null;

function safeSetChecked(id, value) { const el = document.getElementById(id); if (el) el.checked = value; }
function safeGetChecked(id) { const el = document.getElementById(id); return el ? el.checked : true; }
function safeSetValue(id, value) { const el = document.getElementById(id); if (el) el.value = value; }

function showSection(id,btn){document.querySelectorAll('.section').forEach(e=>e.classList.remove('active'));document.querySelectorAll('.nav-item').forEach(e=>e.classList.remove('active'));document.getElementById(id).classList.add('active');btn.classList.add('active')}

function setStatus(msg, isError=false){
    const box = document.getElementById('statusBox');
    box.textContent = msg;
    if(isError) {
        box.style.background = 'rgba(255,107,107,0.2)';
        box.style.color = '#ff6b6b';
        box.style.border = '1px solid #ff6b6b';
    } else {
        box.style.background = 'rgba(118,255,159,0.2)';
        box.style.color = '#76ff9f';
        box.style.border = '1px solid #76ff9f';
    }
}

function listToText(v){return (v||[]).join('\\n')}
function textToList(v){return v.split('\\n').map(x=>x.trim()).filter(Boolean)}
async function api(path,opts={}){const res=await fetch(path,Object.assign({credentials:'same-origin',headers:{'Content-Type':'application/json'}},opts));const ct=res.headers.get('Content-Type')||'';if(ct.includes('application/json')) return await res.json();throw new Error('Unexpected response')}
function setPreview(id,src){const img=document.getElementById(id);if(src){img.src=src;img.classList.remove('hidden')}else{img.removeAttribute('src');img.classList.add('hidden')}}

async function loadData() {
    setStatus('กำลังดาวน์โหลดข้อมูล...');
    try {
        const status = await api('/api/admin/status');
        if(!status.ok) { location.href='/admin'; return; }
        
        appData = await api('/api/data');
        renderAll();
        await loadHistory();
        
        const now = new Date().toLocaleTimeString('th-TH');
        setStatus(`ดาวน์โหลดข้อมูลล่าสุดแล้ว ณ เวลา ${now}`);
    } catch (err) {
        setStatus('เกิดข้อผิดพลาดในการโหลดข้อมูล!', true);
        console.error("โหลดข้อมูลพังเพราะ:", err);
    }
}

function renderAll(){
    if(!appData) return;
    const c=appData.character||{},s=appData.site_settings||{},t=appData.theme||{};
    document.getElementById('updatedAt').textContent=appData.updated_at||'-';
    
    // Character Admin Portrait
    const portPreview = document.getElementById('admin_portrait_preview');
    const portEmpty = document.getElementById('admin_portrait_empty');
    if(c.portrait_data) {
        portPreview.src = c.portrait_data;
        portPreview.style.display = 'block';
        portEmpty.style.display = 'none';
    } else {
        portPreview.style.display = 'none';
        portEmpty.style.display = 'block';
    }

    for(const k of ['name','nickname','title','race','class','level','subclass','concept','hp','mp','ac','speed','spell_attack','spell_save_dc','concept_details','backstory','story_summary','goal']){
        safeSetValue('character_'+k, c[k]||'');
    }
    safeSetValue('character_features', listToText(c.features));
    safeSetValue('character_skills', listToText(c.skills));
    safeSetValue('character_cantrips', listToText(c.cantrips));
    safeSetValue('character_prepared_spells', listToText(c.prepared_spells));
    safeSetValue('character_inventory', listToText(c.inventory));
    
    safeSetValue('free_notes', appData.free_notes||'');
    safeSetChecked('toggle_public_edit_enabled', !!s.public_edit_enabled);
    safeSetChecked('toggle_public_portrait', !!s.public_allow_portrait_upload);
    safeSetChecked('toggle_public_friend', !!s.public_allow_friend_edit);
    safeSetChecked('toggle_public_pet', !!s.public_allow_pet_edit);
    safeSetValue('new_recovery_code', s.admin_recovery_code||'');
    
    safeSetValue('theme_site_title', t.site_title||'');
    safeSetValue('theme_hero_subtitle', t.hero_subtitle||'');
    safeSetValue('theme_rarity_label', t.rarity_label||'Legendary Archivist');
    safeSetValue('theme_opening_quote', t.opening_quote||'');
    safeSetValue('theme_bg_gradient_start', t.bg_gradient_start||'#07111d');
    safeSetValue('theme_bg_gradient_mid', t.bg_gradient_mid||'#102448');
    safeSetValue('theme_bg_gradient_end', t.bg_gradient_end||'#0c1f39');
    safeSetValue('theme_text_main', t.text_main||'#f5f8ff');
    safeSetValue('theme_accent_primary', t.accent_primary||'#f2d590');
    safeSetValue('theme_accent_secondary', t.accent_secondary||'#ff8cd0');
    safeSetValue('theme_accent_tertiary', t.accent_tertiary||'#845dff');
    
    safeSetChecked('theme_show_title_card', t.show_title_card!==false);
    safeSetChecked('theme_show_story_summary', t.show_story_summary!==false);
    safeSetChecked('theme_show_gallery', t.show_gallery!==false);
    safeSetChecked('theme_show_timeline', t.show_timeline!==false);
    safeSetChecked('theme_show_friends', t.show_friends!==false);
    safeSetChecked('theme_show_pets', t.show_pets!==false);
    safeSetChecked('theme_show_inventory', t.show_inventory!==false);
    safeSetChecked('theme_show_spells', t.show_spells!==false);
    safeSetChecked('theme_show_skills', t.show_skills!==false);
    safeSetChecked('theme_show_goal', t.show_goal!==false);
    
    setPreview('preview_background_image',t.background_image||'');
    setPreview('preview_panel_background_image',t.panel_background_image||'');
    setPreview('preview_logo_image',t.logo_image||'');
    
    renderDash();
    renderActiveCompanion();
    renderInbox();
    renderDataManagerGrids(); 
}

function renderDash(){
    document.getElementById('dashboardSummary').innerHTML=
        `🔸 <b>ตัวละคร:</b> ${appData.character.name||'-'} (Lv. ${appData.character.level||'-'})<br>`+
        `🔸 <b>เพื่อน:</b> ${appData.friends.length} คน | <b>สัตว์เลี้ยง:</b> ${appData.pets.length} ตัว<br>`+
        `🔸 <b>ไทม์ไลน์:</b> ${appData.logs.length} บันทึก<br>`+
        `🔸 <b>ระบบเปิดให้วิกิแก้ได้:</b> ${appData.site_settings.public_edit_enabled?'✅ เปิด':'❌ ปิด'}`;
}

function renderActiveCompanion(){
    const sel=document.getElementById('active_companion');
    sel.innerHTML='<option value="">อัตโนมัติ (ตัวแรกสุดที่ร่วมเดินทาง)</option>';
    (appData.pets||[]).forEach(p=>{
        const op=document.createElement('option');
        op.value=p.name; op.textContent=`${p.name||'-'} (${p.status||'-'})`;
        if(op.value===appData.site_settings.active_companion) op.selected=true;
        sel.appendChild(op);
    });
}

function renderInbox(){
    const cList=document.getElementById('admin-comments'); cList.innerHTML='';
    if(!(appData.comments||[]).length) cList.innerHTML='<div class="small">ไม่มีความคิดเห็น</div>';
    (appData.comments||[]).forEach((c,i)=>{
        const d=document.createElement('div'); d.className='list-item';
        d.innerHTML=`<div class='list-item-content'>
            <strong style="color:var(--primary)">${c.name}</strong> <span class='small'>(${c.date})</span>
            <div style="margin-top:4px;">${c.message}</div>
        </div><button class='btn danger' onclick='deleteItem("comments", ${i})'>ลบ</button>`;
        cList.appendChild(d);
    });
    
    const mList=document.getElementById('admin-contact'); mList.innerHTML='';
    if(!(appData.contact_messages||[]).length) mList.innerHTML='<div class="small">ไม่มีข้อความติดต่อ</div>';
    (appData.contact_messages||[]).forEach((m,i)=>{
        const d=document.createElement('div'); d.className='list-item';
        d.innerHTML=`<div class='list-item-content'>
            <strong style="color:var(--secondary)">จาก: ${m.email}</strong> <span class='small'>(${m.date})</span>
            <div style="margin-top:4px;">${m.message}</div>
        </div><button class='btn danger' onclick='deleteItem("contact_messages", ${i})'>ลบ</button>`;
        mList.appendChild(d);
    });
}

// ================= Admin Photo Grid Renderer =================
function renderDataManagerGrids() {
    // 1. Logs
    const logList = document.getElementById('admin-logs-list'); logList.innerHTML='';
    if(!(appData.logs||[]).length) logList.innerHTML='<div class="small">ไม่มีบันทึกไทม์ไลน์</div>';
    (appData.logs||[]).forEach((log, i) => {
        const d = document.createElement('div'); d.className='admin-card log-card';
        d.innerHTML = `<div>
            ${log.image ? '<img src="'+log.image+'">' : '<div style="aspect-ratio:16/9; background:#0a1320; border-radius:12px; margin-bottom:12px; display:flex; align-items:center; justify-content:center; color:#555;">ไม่มีภาพ</div>'}
            <h3>${log.title || '-'}</h3>
            <p>${log.content || '-'}</p>
        </div>
        <div style="display:flex; gap:8px; justify-content:center; margin-top:8px;">
            <button class='btn' style="flex:1;" onclick='openEditLogModal(${i})'>✏️ แก้ไข</button>
            <button class='btn danger' style="flex:1;" onclick='deleteItem("logs", ${i})'>🗑️ ลบ</button>
        </div>`;
        logList.appendChild(d);
    });

    // 2. Friends
    const friendList = document.getElementById('admin-friends-list'); friendList.innerHTML='';
    if(!(appData.friends||[]).length) friendList.innerHTML='<div class="small">ไม่มีเพื่อน</div>';
    (appData.friends||[]).forEach((f, i) => {
        const d = document.createElement('div'); d.className='admin-card';
        d.innerHTML = `<div>
            ${f.image ? '<img src="'+f.image+'">' : '<div style="aspect-ratio:1/1; background:#0a1320; border-radius:12px; margin-bottom:12px; display:flex; align-items:center; justify-content:center; color:#555;">ไม่มีภาพ</div>'}
            <h3>${f.name || '-'}</h3>
            <p>เผ่า: ${f.race || '-'}</p>
        </div>
        <div style="display:flex; gap:8px; justify-content:center; margin-top:8px;">
            <button class='btn' style="flex:1;" onclick='openEditFriendModal(${i})'>✏️ แก้ไข</button>
            <button class='btn danger' style="flex:1;" onclick='deleteItem("friends", ${i})'>🗑️ ลบ</button>
        </div>`;
        friendList.appendChild(d);
    });

    // 3. Pets
    const petList = document.getElementById('admin-pets-list'); petList.innerHTML='';
    if(!(appData.pets||[]).length) petList.innerHTML='<div class="small">ไม่มีสัตว์เลี้ยง</div>';
    (appData.pets||[]).forEach((p, i) => {
        const d = document.createElement('div'); d.className='admin-card';
        d.innerHTML = `<div>
            ${p.image ? '<img src="'+p.image+'">' : '<div style="aspect-ratio:1/1; background:#0a1320; border-radius:12px; margin-bottom:12px; display:flex; align-items:center; justify-content:center; color:#555;">ไม่มีภาพ</div>'}
            <h3>${p.name || '-'}</h3>
            <p>เผ่า: ${p.race || '-'}<br><span class="status-badge" style="padding:2px 8px; font-size:0.8rem;">${p.status || '-'}</span></p>
        </div>
        <div style="display:flex; gap:8px; justify-content:center; margin-top:8px;">
            <button class='btn' style="flex:1;" onclick='openEditPetModal(${i})'>✏️ แก้ไข</button>
            <button class='btn danger' style="flex:1;" onclick='deleteItem("pets", ${i})'>🗑️ ลบ</button>
        </div>`;
        petList.appendChild(d);
    });
}

// ================= Global Modal Config =================
let editIndex = -1;
let currentImgBase64 = '';

function closeModal(modalId) {
    document.getElementById(modalId).classList.remove('active');
    editIndex = -1;
    currentImgBase64 = '';
}

function applyPreview(previewId, noImgId, btnId) {
    const preview = document.getElementById(previewId);
    const noImg = document.getElementById(noImgId);
    const btn = document.getElementById(btnId);
    
    if(currentImgBase64) {
        preview.src = currentImgBase64;
        preview.style.display = 'block';
        btn.style.display = 'inline-block';
        noImg.style.display = 'none';
    } else {
        preview.style.display = 'none';
        btn.style.display = 'none';
        noImg.style.display = 'block';
    }
}

// ================= Edit Log =================
function openEditLogModal(index) {
    editIndex = index;
    const log = appData.logs[index];
    document.getElementById('edit_log_title').value = log.title || '';
    document.getElementById('edit_log_date').value = log.date || '';
    document.getElementById('edit_log_content').value = log.content || '';
    document.getElementById('edit_log_video').value = log.video_url || '';
    document.getElementById('edit_log_image').value = '';
    currentImgBase64 = log.image || '';
    applyPreview('edit_log_preview', 'edit_log_no_image', 'btn_remove_log_img');
    document.getElementById('editLogModal').classList.add('active');
}

function removeEditLogImage() { currentImgBase64 = ''; applyPreview('edit_log_preview', 'edit_log_no_image', 'btn_remove_log_img'); }

async function saveEditLog() {
    if(editIndex < 0) return;
    setStatus('กำลังบันทึกการแก้ไข...');
    const log = appData.logs[editIndex];
    log.title = document.getElementById('edit_log_title').value.trim();
    log.date = document.getElementById('edit_log_date').value.trim();
    log.content = document.getElementById('edit_log_content').value.trim();
    log.video_url = document.getElementById('edit_log_video').value.trim();
    
    const file = document.getElementById('edit_log_image').files[0];
    const applyAndSave = async () => {
        const r = await api('/api/save', {method:'POST', body:JSON.stringify(appData)});
        if(r.ok) {
            appData = r.data; renderAll(); closeModal('editLogModal');
            setStatus(`บันทึกและดาวน์โหลดข้อมูลล่าสุดแล้ว ณ เวลา ${new Date().toLocaleTimeString('th-TH')}`);
        } else setStatus('แก้ไขไม่สำเร็จ: ' + r.message, true);
    };

    if(file) {
        const rd = new FileReader();
        rd.onload = async e => { log.image = e.target.result; await applyAndSave(); };
        rd.readAsDataURL(file);
    } else { log.image = currentImgBase64; await applyAndSave(); }
}

// ================= Edit Friend =================
function openEditFriendModal(index) {
    editIndex = index;
    const f = appData.friends[index];
    document.getElementById('edit_friend_name').value = f.name || '';
    document.getElementById('edit_friend_race').value = f.race || '';
    document.getElementById('edit_friend_image').value = '';
    currentImgBase64 = f.image || '';
    applyPreview('edit_friend_preview', 'edit_friend_no_image', 'btn_remove_friend_img');
    document.getElementById('editFriendModal').classList.add('active');
}

function removeEditFriendImage() { currentImgBase64 = ''; applyPreview('edit_friend_preview', 'edit_friend_no_image', 'btn_remove_friend_img'); }

async function saveEditFriend() {
    if(editIndex < 0) return;
    setStatus('กำลังบันทึกเพื่อน...');
    const f = appData.friends[editIndex];
    f.name = document.getElementById('edit_friend_name').value.trim();
    f.race = document.getElementById('edit_friend_race').value.trim();
    
    const file = document.getElementById('edit_friend_image').files[0];
    const applyAndSave = async () => {
        const r = await api('/api/save', {method:'POST', body:JSON.stringify(appData)});
        if(r.ok) {
            appData = r.data; renderAll(); closeModal('editFriendModal');
            setStatus(`บันทึกสำเร็จ ณ เวลา ${new Date().toLocaleTimeString('th-TH')}`);
        } else setStatus('แก้ไขไม่สำเร็จ', true);
    };

    if(file) {
        const rd = new FileReader();
        rd.onload = async e => { f.image = e.target.result; await applyAndSave(); };
        rd.readAsDataURL(file);
    } else { f.image = currentImgBase64; await applyAndSave(); }
}

// ================= Edit Pet =================
function openEditPetModal(index) {
    editIndex = index;
    const p = appData.pets[index];
    document.getElementById('edit_pet_name').value = p.name || '';
    document.getElementById('edit_pet_race').value = p.race || '';
    document.getElementById('edit_pet_status').value = p.status || 'ร่วมเดินทาง';
    document.getElementById('edit_pet_image').value = '';
    currentImgBase64 = p.image || '';
    applyPreview('edit_pet_preview', 'edit_pet_no_image', 'btn_remove_pet_img');
    document.getElementById('editPetModal').classList.add('active');
}

function removeEditPetImage() { currentImgBase64 = ''; applyPreview('edit_pet_preview', 'edit_pet_no_image', 'btn_remove_pet_img'); }

async function saveEditPet() {
    if(editIndex < 0) return;
    setStatus('กำลังบันทึกสัตว์เลี้ยง...');
    const p = appData.pets[editIndex];
    p.name = document.getElementById('edit_pet_name').value.trim();
    p.race = document.getElementById('edit_pet_race').value.trim();
    p.status = document.getElementById('edit_pet_status').value;
    
    const file = document.getElementById('edit_pet_image').files[0];
    const applyAndSave = async () => {
        const r = await api('/api/save', {method:'POST', body:JSON.stringify(appData)});
        if(r.ok) {
            appData = r.data; renderAll(); closeModal('editPetModal');
            setStatus(`บันทึกสำเร็จ ณ เวลา ${new Date().toLocaleTimeString('th-TH')}`);
        } else setStatus('แก้ไขไม่สำเร็จ', true);
    };

    if(file) {
        const rd = new FileReader();
        rd.onload = async e => { p.image = e.target.result; await applyAndSave(); };
        rd.readAsDataURL(file);
    } else { p.image = currentImgBase64; await applyAndSave(); }
}

// ================= Character Portrait Admin Upload =================
async function uploadAdminPortrait() {
    const file = document.getElementById('admin_portrait_file').files[0];
    if(!file) return setStatus('กรุณาเลือกไฟล์ภาพตัวละครก่อน', true);
    setStatus('กำลังอัปโหลดภาพตัวละคร...');
    const rd = new FileReader();
    rd.onload = async e => {
        appData.character.portrait_data = e.target.result;
        const r = await api('/api/save', {method:'POST', body:JSON.stringify(appData)});
        if(r.ok) {
            appData = r.data; renderAll();
            document.getElementById('admin_portrait_file').value = '';
            setStatus(`บันทึกภาพตัวละครแล้ว ณ เวลา ${new Date().toLocaleTimeString('th-TH')}`);
        } else setStatus('อัปโหลดไม่สำเร็จ', true);
    };
    rd.readAsDataURL(file);
}

async function removeAdminPortrait() {
    if(!confirm("ต้องการลบภาพตัวละครใช่หรือไม่?")) return;
    appData.character.portrait_data = "";
    const r = await api('/api/save', {method:'POST', body:JSON.stringify(appData)});
    if(r.ok) {
        appData = r.data; renderAll();
        setStatus(`ลบภาพตัวละครแล้ว ณ เวลา ${new Date().toLocaleTimeString('th-TH')}`);
    }
}

// ================= Sync & System =================
async function forceSyncData() {
    document.getElementById('syncWarning').style.display='none';
    await loadData();
}

setInterval(async () => {
    if(!appData) return;
    try {
        const r = await fetch('/api/last_update');
        const j = await r.json();
        if(j.updated_at && j.updated_at !== appData.updated_at) {
            const warn = document.getElementById('syncWarning');
            warn.style.display = 'block';
            warn.innerHTML = `⚠️ ข้อมูลในเซิร์ฟเวอร์เพิ่งถูกอัปเดตจากผู้เข้าชม! (อัปเดตล่าสุด: ${j.updated_at}) 
                <button class="btn" style="padding:4px 12px; margin-left:15px; background:#fff; color:#d32f2f;" onclick="forceSyncData()">🔄 บังคับดาวน์โหลดข้อมูลใหม่เดี๋ยวนี้</button>`;
            setStatus('มีข้อมูลใหม่รอการดาวน์โหลด!', true);
        }
    } catch(e) {}
}, 3000);

async function deleteItem(type, index) {
    if(!confirm('ยืนยันการลบข้อมูลนี้? (ไม่สามารถย้อนกลับได้นอกจากจะกู้คืนจาก Backup)')) return;
    appData[type].splice(index, 1);
    const r = await api('/api/save', {method:'POST', body:JSON.stringify(appData)});
    if(r.ok) {
        appData = r.data;
        renderAll();
        setStatus('ลบข้อมูลเรียบร้อยแล้ว');
    } else {
        setStatus('ลบไม่สำเร็จ');
    }
}

async function loadHistory(){
    const items=await api('/api/history');
    const hList=document.getElementById('historyList'); hList.innerHTML='';
    if(!items.length){hList.innerHTML='<div class="small">ยังไม่มีประวัติการแก้ไข</div>';return;}
    items.forEach(item=>{
        const d=document.createElement('div'); d.className='list-item';
        d.innerHTML=`<div class='list-item-content'>
            <strong>${item.modified}</strong><br><span class='small'>${item.filename}</span>
        </div>
        <div style='display:flex;gap:8px;'>
            <button class='btn' style='padding:6px 12px;'>ย้อนกลับ</button>
            <button class='btn danger' style='padding:6px 12px;'>ลบ</button>
        </div>`;
        const buttons=d.querySelectorAll('button');
        buttons[0].onclick=async()=>{
            if(!confirm('ต้องการย้อนกลับไปใช้ข้อมูลเวอร์ชันนี้ใช่หรือไม่? ข้อมูลปัจจุบันจะถูกแทนที่ทั้งหมด!'))return;
            const r=await api('/api/restore',{method:'POST',body:JSON.stringify({filename:item.filename})});
            if(r.ok){appData=r.data; renderAll(); await loadHistory(); setStatus('ย้อนกลับข้อมูลเรียบร้อยแล้ว');}
        };
        buttons[1].onclick=async()=>{
            if(!confirm('ต้องการลบไฟล์ Backup นี้ทิ้งถาวรใช่หรือไม่?'))return;
            const r=await api('/api/admin/delete_history',{method:'POST',body:JSON.stringify({filename:item.filename})});
            if(r.ok){await loadHistory(); setStatus('ลบไฟล์ Backup เรียบร้อยแล้ว');}
        };
        hList.appendChild(d);
    });
}

function collect(){
    appData.character={...appData.character,
        name:document.getElementById('character_name').value,
        nickname:document.getElementById('character_nickname').value,
        title:document.getElementById('character_title').value,
        race:document.getElementById('character_race').value,
        class:document.getElementById('character_class').value,
        level:document.getElementById('character_level').value,
        subclass:document.getElementById('character_subclass').value,
        concept:document.getElementById('character_concept').value,
        hp:document.getElementById('character_hp').value,
        mp:document.getElementById('character_mp').value,
        ac:document.getElementById('character_ac').value,
        speed:document.getElementById('character_speed').value,
        spell_attack:document.getElementById('character_spell_attack').value,
        spell_save_dc:document.getElementById('character_spell_save_dc').value,
        concept_details:document.getElementById('character_concept_details').value,
        features:textToList(document.getElementById('character_features').value),
        skills:textToList(document.getElementById('character_skills').value),
        cantrips:textToList(document.getElementById('character_cantrips').value),
        prepared_spells:textToList(document.getElementById('character_prepared_spells').value),
        inventory:textToList(document.getElementById('character_inventory').value),
        backstory:document.getElementById('character_backstory').value,
        story_summary:document.getElementById('character_story_summary').value,
        goal:document.getElementById('character_goal').value
    };
    appData.free_notes=document.getElementById('free_notes').value;
    appData.site_settings.active_companion=document.getElementById('active_companion').value;
    appData.site_settings.public_edit_enabled=document.getElementById('toggle_public_edit_enabled').checked;
    appData.site_settings.public_allow_portrait_upload=document.getElementById('toggle_public_portrait').checked;
    appData.site_settings.public_allow_friend_edit=document.getElementById('toggle_public_friend').checked;
    appData.site_settings.public_allow_pet_edit=document.getElementById('toggle_public_pet').checked;
    appData.theme={...appData.theme,
        site_title:document.getElementById('theme_site_title').value,
        hero_subtitle:document.getElementById('theme_hero_subtitle').value,
        rarity_label:document.getElementById('theme_rarity_label').value,
        opening_quote:document.getElementById('theme_opening_quote').value,
        bg_gradient_start:document.getElementById('theme_bg_gradient_start').value,
        bg_gradient_mid:document.getElementById('theme_bg_gradient_mid').value,
        bg_gradient_end:document.getElementById('theme_bg_gradient_end').value,
        text_main:document.getElementById('theme_text_main').value,
        accent_primary:document.getElementById('theme_accent_primary').value,
        accent_secondary:document.getElementById('theme_accent_secondary').value,
        accent_tertiary:document.getElementById('theme_accent_tertiary').value,
        show_story_summary:document.getElementById('theme_show_story_summary').checked,
        show_gallery:document.getElementById('theme_show_gallery').checked,
        show_timeline:document.getElementById('theme_show_timeline').checked,
        show_friends:document.getElementById('theme_show_friends').checked,
        show_pets:document.getElementById('theme_show_pets').checked,
        show_inventory:document.getElementById('theme_show_inventory').checked,
        show_spells:document.getElementById('theme_show_spells').checked,
        show_skills:document.getElementById('theme_show_skills').checked,
        show_goal:document.getElementById('theme_show_goal').checked,
        show_title_card:document.getElementById('theme_show_title_card').checked
    };
}

async function saveAll(){
    setStatus('กำลังบันทึก...');
    collect();
    const r=await api('/api/save',{method:'POST',body:JSON.stringify(appData)});
    if(r.ok){appData=r.data; renderAll(); await loadHistory(); setStatus('บันทึกข้อมูลและสร้าง Backup อัตโนมัติแล้ว');}
    else setStatus(r.message||'บันทึกไม่สำเร็จ');
}

async function uploadThemeImage(themeKey,inputId){
    const file=document.getElementById(inputId).files[0];
    if(!file){setStatus('กรุณาเลือกไฟล์ภาพก่อน');return;}
    const rd=new FileReader();
    rd.onload=async e=>{
        const r=await api('/api/admin/theme_image',{method:'POST',body:JSON.stringify({theme_key:themeKey,data_url:e.target.result})});
        if(r.ok){appData=r.data; renderAll(); setStatus('อัปโหลดภาพเรียบร้อยแล้ว');}
        else setStatus(r.message||'อัปโหลดไม่สำเร็จ');
    };
    rd.readAsDataURL(file);
}

async function clearThemeImage(themeKey){
    const r=await api('/api/admin/theme_image',{method:'POST',body:JSON.stringify({theme_key:themeKey,data_url:''})});
    if(r.ok){appData=r.data; renderAll(); setStatus('ลบภาพเรียบร้อยแล้ว');}
}

function addLog(){
    const title=document.getElementById('admin_newLogTitle').value.trim()||'บันทึกใหม่';
    const date=document.getElementById('admin_newLogDate').value.trim()||new Date().toLocaleString('th-TH');
    const content=document.getElementById('admin_newLogContent').value.trim();
    const video_url=document.getElementById('admin_newLogVideo').value.trim();
    const file=(document.getElementById('admin_newLogImage')||{}).files?.[0];
    
    const apply=async(imageData)=>{
        appData.logs.unshift({title,date,content,video_url,image:imageData||''});
        const r=await api('/api/save',{method:'POST',body:JSON.stringify(appData)});
        if(r.ok){
            appData=r.data; renderAll(); await loadHistory();
            document.getElementById('admin_newLogTitle').value='';
            document.getElementById('admin_newLogDate').value='';
            document.getElementById('admin_newLogContent').value='';
            document.getElementById('admin_newLogVideo').value='';
            document.getElementById('admin_newLogImage').value='';
            setStatus('เพิ่มบันทึกการผจญภัยใหม่เรียบร้อยแล้ว');
        }else setStatus('เพิ่มบันทึกไม่สำเร็จ');
    };
    if(file){const rd=new FileReader(); rd.onload=async e=>apply(e.target.result); rd.readAsDataURL(file);} else apply('');
}

async function resetToDefault(){
    if(!confirm('คำเตือนระดับอันตราย: ข้อมูลทั้งหมดจะถูกลบและกลับไปเป็นค่าเริ่มต้นจากโรงงาน ยืนยันหรือไม่?'))return;
    const r=await api('/api/reset',{method:'POST'});
    if(r.ok){appData=r.data; renderAll(); await loadHistory(); setStatus('ล้างข้อมูลเป็นค่าเริ่มต้นแล้ว');}
}

async function changeAdminPassword(){
    const r=await api('/api/admin/change_password',{method:'POST',body:JSON.stringify({
        current_password:document.getElementById('current_admin_password').value,
        new_password:document.getElementById('new_admin_password').value
    })});
    setStatus(r.ok?'เปลี่ยนรหัสผ่านเรียบร้อยแล้ว':(r.message||'รหัสผ่านเดิมไม่ถูกต้อง'));
    if(r.ok) { document.getElementById('current_admin_password').value=''; document.getElementById('new_admin_password').value=''; }
}

async function resetAdminPassword(){
    const r=await api('/api/admin/reset_password',{method:'POST',body:JSON.stringify({
        recovery_code:document.getElementById('current_recovery_code').value,
        new_password:document.getElementById('reset_admin_password').value
    })});
    setStatus(r.ok?'รีเซ็ตรหัสผ่านด้วย Recovery Code แล้ว':(r.message||'Recovery Code ไม่ถูกต้อง'));
}

async function changeRecoveryCode(){
    const r=await api('/api/admin/change_recovery_code',{method:'POST',body:JSON.stringify({
        new_recovery_code:document.getElementById('new_recovery_code').value
    })});
    setStatus(r.ok?'เปลี่ยน Recovery Code สำเร็จ':(r.message||'ไม่สำเร็จ'));
}

async function logoutAdmin(){
    await api('/api/admin/logout',{method:'POST'});
    location.href='/admin';
}

function exportJson(){ window.open('/api/export','_blank'); }

function initParticles(){const canvas=document.getElementById('particleCanvas'),ctx=canvas.getContext('2d');let w,h,p=[];function resize(){w=canvas.width=window.innerWidth;h=canvas.height=window.innerHeight;p=Array.from({length:Math.min(80,Math.floor(w/22))},()=>({x:Math.random()*w,y:Math.random()*h,r:Math.random()*2.2+0.6,vx:(Math.random()-.5)*.18,vy:Math.random()*-.35-.08,a:Math.random()*.6+.15}))}function draw(){ctx.clearRect(0,0,w,h);for(const o of p){o.x+=o.vx;o.y+=o.vy;if(o.y<-10)o.y=h+10;if(o.x<-10)o.x=w+10;if(o.x>w+10)o.x=-10;ctx.beginPath();ctx.fillStyle=`rgba(242,213,144,${o.a})`;ctx.arc(o.x,o.y,o.r,0,Math.PI*2);ctx.fill()}requestAnimationFrame(draw)}resize();window.addEventListener('resize',resize);draw()}
window.addEventListener('DOMContentLoaded',()=>{initParticles();loadData();});
</script></body></html>"""

class AppHandler(BaseHTTPRequestHandler):
    def _send_json(self, obj, status=200, extra_headers=None):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if extra_headers:
            for k, v in extra_headers:
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html, status=200):
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            self._send_html(PORTAL_HTML); return
        if path == "/public":
            self._send_html(PUBLIC_HTML); return
        if path == "/admin":
            self._send_html(ADMIN_HTML if is_admin_authenticated(self) else ADMIN_LOGIN_HTML); return
        if path == "/api/data":
            self._send_json(load_data()); return
        if path == "/api/last_update":
            data = load_data()
            self._send_json({"updated_at": data.get("updated_at", "")}); return
        if path == "/api/history":
            self._send_json(list_history()); return
        if path == "/api/admin/status":
            self._send_json({"ok": is_admin_authenticated(self)}); return
        if path == "/api/export":
            if not is_admin_authenticated(self):
                self.send_error(403, "Forbidden"); return
            data = json.dumps(load_data(), ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="sodium_data_export.json"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data); return
        self.send_error(404, "Not Found")

    def do_POST(self):
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
        except Exception:
            payload = {}

        if path == "/api/admin/login":
            data = load_data()
            if payload.get("password", "") == data.get("site_settings", {}).get("admin_password", ""):
                token = secrets.token_urlsafe(24)
                ADMIN_SESSIONS.add(token)
                self._send_json({"ok": True}, extra_headers=[("Set-Cookie", f"admin_session={token}; Path=/; HttpOnly; SameSite=Lax")])
            else:
                self._send_json({"ok": False, "message": "รหัสผ่านไม่ถูกต้อง"}, status=403)
            return

        if path == "/api/admin/logout":
            token = get_session_token(self)
            if token in ADMIN_SESSIONS:
                ADMIN_SESSIONS.discard(token)
            self._send_json({"ok": True}, extra_headers=[("Set-Cookie", "admin_session=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax")])
            return

        if path == "/api/admin/change_password":
            if not require_admin(self): return
            data = load_data()
            if payload.get("current_password", "") != data.get("site_settings", {}).get("admin_password", ""):
                self._send_json({"ok": False, "message": "รหัสผ่านปัจจุบันไม่ถูกต้อง"}, status=403); return
            new_password = payload.get("new_password", "")
            if not new_password:
                self._send_json({"ok": False, "message": "รหัสผ่านใหม่ห้ามว่าง"}, status=400); return
            data["site_settings"]["admin_password"] = new_password
            self._send_json({"ok": True, "data": save_data(data, create_backup=True)}); return

        if path == "/api/admin/reset_password":
            data = load_data()
            if payload.get("recovery_code", "") != data.get("site_settings", {}).get("admin_recovery_code", ""):
                self._send_json({"ok": False, "message": "Recovery Code ไม่ถูกต้อง"}, status=403); return
            new_password = payload.get("new_password", "")
            if not new_password:
                self._send_json({"ok": False, "message": "รหัสผ่านใหม่ห้ามว่าง"}, status=400); return
            data["site_settings"]["admin_password"] = new_password
            self._send_json({"ok": True, "data": save_data(data, create_backup=True)}); return

        if path == "/api/admin/change_recovery_code":
            if not require_admin(self): return
            new_code = payload.get("new_recovery_code", "")
            if not new_code:
                self._send_json({"ok": False, "message": "Recovery Code ใหม่ห้ามว่าง"}, status=400); return
            data = load_data()
            data["site_settings"]["admin_recovery_code"] = new_code
            self._send_json({"ok": True, "data": save_data(data, create_backup=True)}); return

        if path == "/api/admin/delete_history":
            if not require_admin(self): return
            try:
                delete_history_file(payload.get("filename", ""))
                self._send_json({"ok": True})
            except Exception as e:
                self._send_json({"ok": False, "message": str(e)}, status=500)
            return

        if path == "/api/admin/theme_image":
            if not require_admin(self): return
            try:
                theme_key = payload.get("theme_key", "")
                allowed = {"background_image", "panel_background_image", "logo_image", "admin_extra_image"}
                if theme_key not in allowed:
                    self._send_json({"ok": False, "message": "theme key ไม่ถูกต้อง"}, status=400); return
                data = load_data()
                data["theme"][theme_key] = payload.get("data_url", "")
                self._send_json({"ok": True, "data": save_data(data, create_backup=True)})
            except Exception as e:
                self._send_json({"ok": False, "message": str(e)}, status=500)
            return

        if path == "/api/save":
            is_admin = is_admin_authenticated(self)
            current_data = load_data()
            if not is_admin and not current_data.get("site_settings", {}).get("public_edit_enabled", True):
                self._send_json({"ok": False, "message": "ระบบปิดการแก้ไขข้อมูลโดยสาธารณะ"}, status=403)
                return
            try:
                self._send_json({"ok": True, "data": save_data(payload, create_backup=True)})
            except Exception as e:
                self._send_json({"ok": False, "message": str(e)}, status=500)
            return

        if path == "/api/portrait":
            try:
                data = load_data()
                data["character"]["portrait_data"] = payload.get("portrait_data", "")
                self._send_json({"ok": True, "data": save_data(data, create_backup=True)})
            except Exception as e:
                self._send_json({"ok": False, "message": str(e)}, status=500)
            return

        if path == "/api/friends":
            try:
                data = load_data()
                data["friends"] = payload.get("friends", [])
                self._send_json({"ok": True, "data": save_data(data, create_backup=True)})
            except Exception as e:
                self._send_json({"ok": False, "message": str(e)}, status=500)
            return

        if path == "/api/pets":
            try:
                data = load_data()
                data["pets"] = payload.get("pets", [])
                self._send_json({"ok": True, "data": save_data(data, create_backup=True)})
            except Exception as e:
                self._send_json({"ok": False, "message": str(e)}, status=500)
            return

        if path == "/api/restore":
            if not require_admin(self): return
            try:
                self._send_json({"ok": True, "data": restore_history(payload.get("filename", ""))})
            except Exception as e:
                self._send_json({"ok": False, "message": str(e)}, status=500)
            return

        if path == "/api/reset":
            if not require_admin(self): return
            self._send_json({"ok": True, "data": save_data(deepcopy(DEFAULT_DATA), create_backup=True)})
            return

        if path == "/api/comment":
            data = load_data()
            new_comment = {
                "name": str(payload.get("name", "ผู้เยี่ยมชม"))[:50],
                "message": str(payload.get("message", ""))[:500],
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            data["comments"].append(new_comment)
            save_data(data, create_backup=False)
            self._send_json({"ok": True})
            return

        if path == "/api/contact":
            data = load_data()
            new_contact = {
                "email": str(payload.get("email", "-"))[:100],
                "message": str(payload.get("message", ""))[:1000],
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            data["contact_messages"].append(new_contact)
            save_data(data, create_backup=False)
            self._send_json({"ok": True})
            return

        self.send_error(404, "Not Found")

    def log_message(self, fmt, *args):
        pass

def port_is_usable(host, port):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind((host, port))
        return True
    except OSError:
        return False

def find_available_port():
    for port in DEFAULT_PORTS:
        if port_is_usable(BIND_HOST, port):
            return port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((BIND_HOST, 0))
        return sock.getsockname()[1]

def get_lan_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return LOCAL_HOST

def open_browser(url):
    try:
        webbrowser.open(url)
    except Exception:
        pass

def main():
    ensure_storage()
    port = find_available_port()
    server = ThreadingHTTPServer((BIND_HOST, port), AppHandler)
    local_portal = f"http://{LOCAL_HOST}:{port}/"
    local_public = f"http://{LOCAL_HOST}:{port}/public"
    local_admin = f"http://{LOCAL_HOST}:{port}/admin"
    lan_ip = get_lan_ip()
    lan_public = f"http://{lan_ip}:{port}/public"
    
    print("=" * 72)
    print(APP_TITLE)
    print("=" * 72)
    print(f"Portal เครื่องนี้:            {local_portal}")
    print(f"เว็บไซต์สาธารณะเครื่องนี้:      {local_public}")
    print(f"เว็บไซต์แอดมินเครื่องนี้:       {local_admin}")
    print(f"เว็บไซต์สาธารณะในวง LAN:    {lan_public}")
    print(f"ไฟล์ข้อมูล: {DATA_FILE}")
    print(f"โฟลเดอร์สำรอง: {BACKUP_DIR}")
    print("รหัสผ่านแอดมินเริ่มต้น: SodiumAdmin#2026")
    print("Recovery Code เริ่มต้น: SodiumRecovery#2026")
    print("=" * 72)
    
    threading.Timer(1.0, lambda: open_browser(local_portal)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nปิดเซิร์ฟเวอร์แล้ว")
    finally:
        server.server_close()

if __name__ == "__main__":
    main()