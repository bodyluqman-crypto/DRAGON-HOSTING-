#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
🐉 DRAGON HOST - نظام استضافة متكامل
كل شيء في ملف واحد - جاهز للنشر على Vercel
"""

import os
import sqlite3
import json
import time
import random
import hashlib
import shutil
import base64
from datetime import datetime, timedelta
from functools import wraps
from werkzeug.utils import secure_filename

from flask import Flask, render_template, request, redirect, url_for, session, jsonify, send_from_directory
from flask_cors import CORS

# ==================== الإعدادات ====================
app = Flask(__name__)
app.config['SECRET_KEY'] = 'dragon_host_ultra_2026'
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB
CORS(app)

# ==================== المجلدات ====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
DB_PATH = os.path.join(BASE_DIR, 'nehost.db')

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ==================== قاعدة البيانات SQLite ====================
def get_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    db = get_db()
    db.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fname TEXT, lname TEXT, username TEXT UNIQUE,
            email TEXT UNIQUE, password TEXT,
            pfp TEXT DEFAULT 'default.png',
            role TEXT DEFAULT 'free',
            status TEXT DEFAULT 'active',
            server_limit INTEGER DEFAULT 1,
            is_admin BOOLEAN DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP,
            telegram_id TEXT
        )
    ''')
    db.execute('''
        CREATE TABLE IF NOT EXISTS servers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            name TEXT,
            folder TEXT UNIQUE,
            status TEXT DEFAULT 'stopped',
            startup TEXT DEFAULT 'main.py',
            pid INTEGER,
            server_status TEXT DEFAULT 'active',
            username TEXT,
            password TEXT,
            port INTEGER,
            server_url TEXT,
            expires_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    db.execute('''
        CREATE TABLE IF NOT EXISTS files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            filename TEXT,
            filepath TEXT,
            size INTEGER,
            uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    db.execute('''
        CREATE TABLE IF NOT EXISTS admin_settings (
            id INTEGER PRIMARY KEY,
            username TEXT,
            password TEXT,
            popup_title TEXT,
            popup_msg TEXT,
            popup_img TEXT,
            show_popup INTEGER DEFAULT 0
        )
    ''')
    
    admin = db.execute('SELECT * FROM admin_settings WHERE id=1').fetchone()
    if not admin:
        db.execute('INSERT INTO admin_settings (id, username, password) VALUES (1, "admin", "Dragon@2024")')
    
    db.commit()
    db.close()

init_db()

# ==================== دوال مساعدة ====================
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(password, password_hash):
    return hash_password(password) == password_hash

def find_user_by_email_or_username(email_or_username):
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE email=? OR username=?', (email_or_username, email_or_username)).fetchone()
    db.close()
    return user

def find_user_by_id(user_id):
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE id=?', (user_id,)).fetchone()
    db.close()
    return user

def get_user_files(user_id):
    db = get_db()
    files = db.execute('SELECT * FROM files WHERE user_id=? ORDER BY uploaded_at DESC', (user_id,)).fetchall()
    db.close()
    return files

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        user = find_user_by_id(session['user_id'])
        if user and user['is_admin'] == 1:
            return f(*args, **kwargs)
        return jsonify({'status': 'error', 'msg': 'Admin access required'}), 403
    return decorated

# ==================== الصفحات الرئيسية ====================

HTML_INDEX = '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>Dragon Host</title>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
    <style>
        *{margin:0;padding:0;box-sizing:border-box}
        @import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&family=Rajdhani:wght@400;600;700&display=swap');
        :root{--dragon-blue:#00B4D8;--dragon-cyan:#00E5FF;--dragon-dark:#0A1628;--dragon-white:#FFFFFF;--dragon-gray:#8E9AAF}
        body{background:var(--dragon-dark);color:var(--dragon-white);font-family:'Rajdhani',sans-serif;min-height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:20px;position:relative;overflow:hidden}
        body::before{content:'';position:fixed;top:0;left:0;width:100%;height:100%;background:radial-gradient(ellipse at 20% 50%,rgba(0,180,216,0.1) 0%,transparent 50%),radial-gradient(ellipse at 80% 50%,rgba(0,229,255,0.05) 0%,transparent 50%);pointer-events:none;z-index:0}
        .snowflakes{position:fixed;top:0;left:0;width:100%;height:100%;pointer-events:none;z-index:999;overflow:hidden}
        .snowflake{position:absolute;top:-10px;color:white;font-size:1em;opacity:0.8;animation:fall linear infinite}
        @keyframes fall{0%{transform:translateY(-10px) rotate(0deg);opacity:0.8}100%{transform:translateY(100vh) rotate(360deg);opacity:0.2}}
        .hero{text-align:center;position:relative;z-index:1;max-width:600px}
        .hero-icon{font-size:80px;color:var(--dragon-blue);margin-bottom:20px;animation:pulse-glow 2s infinite}
        @keyframes pulse-glow{0%,100%{transform:scale(1);text-shadow:0 0 20px rgba(0,180,216,0.2)}50%{transform:scale(1.05);text-shadow:0 0 50px rgba(0,180,216,0.5)}}
        .hero h1{font-family:'Orbitron',monospace;font-weight:900;font-size:36px;background:linear-gradient(135deg,var(--dragon-blue),var(--dragon-cyan));-webkit-background-clip:text;-webkit-text-fill-color:transparent}
        .hero p{color:var(--dragon-gray);font-size:18px;margin:20px 0 30px;line-height:1.8}
        .hero-buttons{display:flex;gap:15px;justify-content:center;flex-wrap:wrap}
        .btn-hero{padding:14px 40px;border-radius:12px;font-family:'Orbitron',monospace;font-weight:700;font-size:14px;text-decoration:none;transition:all 0.3s;display:inline-flex;align-items:center;gap:10px}
        .btn-hero-primary{background:linear-gradient(135deg,var(--dragon-blue),#0077B6);color:white;box-shadow:0 4px 30px rgba(0,180,216,0.3)}
        .btn-hero-primary:hover{transform:translateY(-3px);box-shadow:0 8px 50px rgba(0,180,216,0.5)}
        .btn-hero-secondary{background:rgba(255,255,255,0.05);color:white;border:1px solid rgba(0,180,216,0.2)}
        .btn-hero-secondary:hover{background:rgba(0,180,216,0.1);border-color:var(--dragon-blue)}
        .lang-toggle{position:fixed;top:20px;right:20px;z-index:1000;background:rgba(0,180,216,0.2);border:1px solid var(--dragon-blue);border-radius:8px;padding:8px 16px;color:white;cursor:pointer;font-family:'Rajdhani',sans-serif;font-weight:700;transition:all 0.3s}
        .lang-toggle:hover{background:rgba(0,180,216,0.4)}
        .music-btn{position:fixed;bottom:20px;right:20px;z-index:1000;background:rgba(0,180,216,0.2);border:1px solid var(--dragon-blue);border-radius:50%;width:50px;height:50px;display:flex;align-items:center;justify-content:center;color:white;cursor:pointer;transition:all 0.3s;font-size:20px}
        .music-btn:hover{background:rgba(0,180,216,0.4);transform:scale(1.1)}
        .features{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:20px;margin-top:40px;width:100%;max-width:500px}
        .feature{background:rgba(20,30,50,0.8);border:1px solid rgba(0,180,216,0.1);border-radius:12px;padding:16px;text-align:center}
        .feature i{color:var(--dragon-blue);font-size:24px;margin-bottom:8px;display:block}
        .feature h4{font-size:13px;color:var(--dragon-white)}
        .feature p{font-size:11px;color:var(--dragon-gray);margin-top:4px}
        .footer{margin-top:40px;color:var(--dragon-gray);font-size:12px}
        .water-effect{position:fixed;bottom:0;left:0;width:100%;height:100px;background:linear-gradient(180deg,transparent,rgba(0,180,216,0.05));pointer-events:none;z-index:0;animation:wave 4s ease-in-out infinite}
        @keyframes wave{0%,100%{transform:translateY(0)}50%{transform:translateY(-10px)}}
        .en{display:inline}.ar{display:none}.lang-ar .en{display:none}.lang-ar .ar{display:inline}
    </style>
</head>
<body id="mainBody">
<button class="lang-toggle" onclick="toggleLang()" id="langBtn">🌐 EN</button>
<button class="music-btn" onclick="toggleMusic()" id="musicBtn"><i class="fas fa-music"></i></button>
<div class="snowflakes" id="snowflakes"></div>
<div class="water-effect"></div>
<audio id="bgMusic" loop><source src="https://www.soundhelix.com/examples/mp3/SoundHelix-Song-1.mp3" type="audio/mpeg"></audio>
<audio id="bgMusic2" loop><source src="https://www.soundhelix.com/examples/mp3/SoundHelix-Song-2.mp3" type="audio/mpeg"></audio>
<div class="hero">
    <div class="hero-icon"><i class="fas fa-dragon"></i></div>
    <h1><span class="en">DRAGON HOST</span><span class="ar">استضافة التنين</span></h1>
    <p><span class="en">Ultimate hosting platform<br>Power of the Dragon in your hands</span><span class="ar">منصة استضافة فائقة<br>قوة التنين بين يديك</span></p>
    <div class="hero-buttons">
        <a href="/login" class="btn-hero btn-hero-primary"><i class="fas fa-sign-in-alt"></i><span class="en">Login</span><span class="ar">تسجيل الدخول</span></a>
        <a href="/signup" class="btn-hero btn-hero-secondary"><i class="fas fa-user-plus"></i><span class="en">Sign Up</span><span class="ar">حساب جديد</span></a>
    </div>
    <div class="features">
        <div class="feature"><i class="fas fa-server"></i><h4><span class="en">Instant Servers</span><span class="ar">خوادم فورية</span></h4><p><span class="en">Fast creation</span><span class="ar">إنشاء سريع</span></p></div>
        <div class="feature"><i class="fas fa-shield-alt"></i><h4><span class="en">Security</span><span class="ar">حماية</span></h4><p><span class="en">Full protection</span><span class="ar">حماية كاملة</span></p></div>
        <div class="feature"><i class="fas fa-bolt"></i><h4><span class="en">Speed</span><span class="ar">سرعة</span></h4><p><span class="en">High performance</span><span class="ar">أداء عالي</span></p></div>
    </div>
    <div class="footer"><span class="en">Dragon Host &copy; 2024 - All rights reserved</span><span class="ar">استضافة التنين &copy; 2024 - جميع الحقوق محفوظة</span></div>
</div>
<script>
function createSnowflakes(){const c=document.getElementById('snowflakes');const f=['❄','❅','❆','✦'];for(let i=0;i<50;i++){const d=document.createElement('div');d.className='snowflake';d.textContent=f[Math.floor(Math.random()*f.length)];d.style.left=Math.random()*100+'%';d.style.fontSize=(Math.random()*20+10)+'px';d.style.opacity=Math.random()*0.6+0.2;d.style.animationDuration=(Math.random()*10+10)+'s';d.style.animationDelay=(Math.random()*10)+'s';c.appendChild(d)}}
createSnowflakes();
let musicPlaying=false;let currentMusic=1;const m1=document.getElementById('bgMusic');const m2=document.getElementById('bgMusic2');
function toggleMusic(){const b=document.getElementById('musicBtn');if(!musicPlaying){m1.play();musicPlaying=true;b.innerHTML='<i class="fas fa-stop"></i>';setInterval(()=>{if(musicPlaying){if(currentMusic===1){m1.pause();m2.play();currentMusic=2}else{m2.pause();m1.play();currentMusic=1}}},30000)}else{m1.pause();m2.pause();musicPlaying=false;b.innerHTML='<i class="fas fa-music"></i>'}}
let lang='en';function toggleLang(){const b=document.getElementById('mainBody');const btn=document.getElementById('langBtn');if(lang==='en'){b.classList.add('lang-ar');lang='ar';btn.textContent='🌐 AR'}else{b.classList.remove('lang-ar');lang='en';btn.textContent='🌐 EN'}}
document.addEventListener('click',()=>{if(!musicPlaying){m1.play().catch(()=>{});musicPlaying=true;document.getElementById('musicBtn').innerHTML='<i class="fas fa-stop"></i>'}},{once:true});
</script>
</body>
</html>
'''

HTML_LOGIN = '''
<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no"><title>Dragon Host - Login</title>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
<style>
*{margin:0;padding:0;box-sizing:border-box}
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&family=Rajdhani:wght@400;600;700&display=swap');
:root{--dragon-blue:#00B4D8;--dragon-cyan:#00E5FF;--dragon-dark:#0A1628;--dragon-white:#FFFFFF;--dragon-gray:#8E9AAF}
body{background:var(--dragon-dark);color:var(--dragon-white);font-family:'Rajdhani',sans-serif;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px;position:relative;overflow:hidden}
body::before{content:'';position:fixed;top:0;left:0;width:100%;height:100%;background:radial-gradient(ellipse at 20% 50%,rgba(0,180,216,0.1) 0%,transparent 50%),radial-gradient(ellipse at 80% 50%,rgba(0,229,255,0.05) 0%,transparent 50%);pointer-events:none;z-index:0}
.snowflakes{position:fixed;top:0;left:0;width:100%;height:100%;pointer-events:none;z-index:999;overflow:hidden}
.snowflake{position:absolute;top:-10px;color:white;font-size:1em;opacity:0.8;animation:fall linear infinite}
@keyframes fall{0%{transform:translateY(-10px) rotate(0deg);opacity:0.8}100%{transform:translateY(100vh) rotate(360deg);opacity:0.2}}
.login-card{background:rgba(15,25,45,0.95);backdrop-filter:blur(20px);border:1px solid rgba(0,180,216,0.15);border-radius:20px;padding:40px 30px;max-width:400px;width:100%;position:relative;z-index:1}
.login-card::before{content:'';position:absolute;top:0;left:0;width:100%;height:3px;background:linear-gradient(90deg,transparent,var(--dragon-blue),transparent)}
.logo{text-align:center;margin-bottom:30px}
.logo-icon{width:70px;height:70px;background:linear-gradient(135deg,var(--dragon-blue),var(--dragon-cyan));border-radius:18px;display:inline-flex;align-items:center;justify-content:center;font-size:32px;color:white;box-shadow:0 0 40px rgba(0,180,216,0.3)}
.logo-text{font-family:'Orbitron',monospace;font-weight:900;font-size:24px;margin-top:12px;background:linear-gradient(135deg,var(--dragon-blue),var(--dragon-cyan));-webkit-background-clip:text;-webkit-text-fill-color:transparent}
.logo-sub{color:var(--dragon-gray);font-size:14px;margin-top:4px;letter-spacing:3px}
.input-group{margin-bottom:16px}
.input-group label{display:block;font-size:12px;color:var(--dragon-gray);text-transform:uppercase;letter-spacing:1px;margin-bottom:6px}
.input-group input{width:100%;padding:14px 18px;background:rgba(255,255,255,0.05);border:1px solid rgba(0,180,216,0.15);border-radius:10px;color:var(--dragon-white);font-family:'Rajdhani',sans-serif;font-size:15px;outline:none;transition:all 0.3s}
.input-group input:focus{border-color:var(--dragon-blue);box-shadow:0 0 30px rgba(0,180,216,0.1)}
.input-group input::placeholder{color:var(--dragon-gray)}
.btn-login{width:100%;padding:16px;background:linear-gradient(135deg,var(--dragon-blue),#0077B6);border:none;border-radius:12px;color:white;font-family:'Orbitron',monospace;font-weight:700;font-size:16px;cursor:pointer;transition:all 0.3s;margin-top:10px;box-shadow:0 4px 30px rgba(0,180,216,0.3)}
.btn-login:hover{transform:translateY(-2px);box-shadow:0 8px 50px rgba(0,180,216,0.5)}
.btn-login:active{transform:scale(0.95)}
.footer-links{text-align:center;margin-top:20px;font-size:14px;color:var(--dragon-gray)}
.footer-links a{color:var(--dragon-blue);text-decoration:none;font-weight:700}
.water-effect{position:fixed;bottom:0;left:0;width:100%;height:100px;background:linear-gradient(180deg,transparent,rgba(0,180,216,0.05));pointer-events:none;z-index:0;animation:wave 4s ease-in-out infinite}
@keyframes wave{0%,100%{transform:translateY(0)}50%{transform:translateY(-10px)}}
.en{display:inline}.ar{display:none}.lang-ar .en{display:none}.lang-ar .ar{display:inline}
</style>
</head>
<body id="mainBody">
<div class="snowflakes" id="snowflakes"></div>
<div class="water-effect"></div>
<div class="login-card">
<div class="logo"><div class="logo-icon"><i class="fas fa-dragon"></i></div><div class="logo-text">DRAGON HOST</div><div class="logo-sub">POWER OF THE DRAGON</div></div>
<form id="loginForm" onsubmit="handleLogin(event)">
<div class="input-group"><label>EMAIL OR USERNAME</label><input type="text" id="email" placeholder="admin" value="admin"></div>
<div class="input-group"><label>PASSWORD</label><input type="password" id="password" placeholder="••••••••" value="Dragon@2024"></div>
<button type="submit" class="btn-login"><i class="fas fa-dragon"></i> LOGIN</button>
</form>
<div class="footer-links">Don't have an account? <a href="/signup">Sign Up</a></div>
</div>
<script>
function createSnowflakes(){const c=document.getElementById('snowflakes');const f=['❄','❅','❆','✦'];for(let i=0;i<30;i++){const d=document.createElement('div');d.className='snowflake';d.textContent=f[Math.floor(Math.random()*f.length)];d.style.left=Math.random()*100+'%';d.style.fontSize=(Math.random()*15+8)+'px';d.style.opacity=Math.random()*0.5+0.2;d.style.animationDuration=(Math.random()*10+10)+'s';d.style.animationDelay=(Math.random()*10)+'s';c.appendChild(d)}}
createSnowflakes();
async function handleLogin(e){e.preventDefault();const email=document.getElementById('email').value;const password=document.getElementById('password').value;const response=await fetch('/login',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:`email=${encodeURIComponent(email)}&password=${encodeURIComponent(password)}`});const data=await response.json();if(data.status==='success'){window.location.href=data.url}else{alert('Login failed: '+(data.msg||'Invalid credentials'))}}
</script>
</body>
</html>
'''

HTML_SIGNUP = '''
<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no"><title>Dragon Host - Sign Up</title>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
<style>
*{margin:0;padding:0;box-sizing:border-box}
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&family=Rajdhani:wght@400;600;700&display=swap');
:root{--dragon-blue:#00B4D8;--dragon-cyan:#00E5FF;--dragon-dark:#0A1628;--dragon-white:#FFFFFF;--dragon-gray:#8E9AAF}
body{background:var(--dragon-dark);color:var(--dragon-white);font-family:'Rajdhani',sans-serif;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px;position:relative;overflow:hidden}
body::before{content:'';position:fixed;top:0;left:0;width:100%;height:100%;background:radial-gradient(ellipse at 20% 50%,rgba(0,180,216,0.1) 0%,transparent 50%),radial-gradient(ellipse at 80% 50%,rgba(0,229,255,0.05) 0%,transparent 50%);pointer-events:none;z-index:0}
.snowflakes{position:fixed;top:0;left:0;width:100%;height:100%;pointer-events:none;z-index:999;overflow:hidden}
.snowflake{position:absolute;top:-10px;color:white;font-size:1em;opacity:0.8;animation:fall linear infinite}
@keyframes fall{0%{transform:translateY(-10px) rotate(0deg);opacity:0.8}100%{transform:translateY(100vh) rotate(360deg);opacity:0.2}}
.signup-card{background:rgba(15,25,45,0.95);backdrop-filter:blur(20px);border:1px solid rgba(0,180,216,0.15);border-radius:20px;padding:30px;max-width:420px;width:100%;position:relative;z-index:1}
.signup-card::before{content:'';position:absolute;top:0;left:0;width:100%;height:3px;background:linear-gradient(90deg,transparent,var(--dragon-blue),transparent)}
.logo{text-align:center;margin-bottom:25px}
.logo-icon{width:60px;height:60px;background:linear-gradient(135deg,var(--dragon-blue),var(--dragon-cyan));border-radius:16px;display:inline-flex;align-items:center;justify-content:center;font-size:28px;color:white;box-shadow:0 0 30px rgba(0,180,216,0.3)}
.logo-text{font-family:'Orbitron',monospace;font-weight:900;font-size:20px;margin-top:10px;background:linear-gradient(135deg,var(--dragon-blue),var(--dragon-cyan));-webkit-background-clip:text;-webkit-text-fill-color:transparent}
.row{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.input-group{margin-bottom:12px}
.input-group label{display:block;font-size:11px;color:var(--dragon-gray);text-transform:uppercase;letter-spacing:1px;margin-bottom:4px}
.input-group input{width:100%;padding:12px 16px;background:rgba(255,255,255,0.05);border:1px solid rgba(0,180,216,0.15);border-radius:10px;color:var(--dragon-white);font-family:'Rajdhani',sans-serif;font-size:14px;outline:none;transition:all 0.3s}
.input-group input:focus{border-color:var(--dragon-blue)}
.btn-signup{width:100%;padding:14px;background:linear-gradient(135deg,var(--dragon-blue),#0077B6);border:none;border-radius:12px;color:white;font-family:'Orbitron',monospace;font-weight:700;font-size:15px;cursor:pointer;transition:all 0.3s;margin-top:10px;box-shadow:0 4px 30px rgba(0,180,216,0.3)}
.btn-signup:hover{transform:translateY(-2px);box-shadow:0 8px 50px rgba(0,180,216,0.5)}
.footer-links{text-align:center;margin-top:16px;font-size:14px;color:var(--dragon-gray)}
.footer-links a{color:var(--dragon-blue);text-decoration:none;font-weight:700}
.water-effect{position:fixed;bottom:0;left:0;width:100%;height:100px;background:linear-gradient(180deg,transparent,rgba(0,180,216,0.05));pointer-events:none;z-index:0;animation:wave 4s ease-in-out infinite}
@keyframes wave{0%,100%{transform:translateY(0)}50%{transform:translateY(-10px)}}
</style>
</head>
<body>
<div class="snowflakes" id="snowflakes"></div>
<div class="water-effect"></div>
<div class="signup-card">
<div class="logo"><div class="logo-icon"><i class="fas fa-dragon"></i></div><div class="logo-text">DRAGON HOST</div></div>
<form id="signupForm" onsubmit="handleSignup(event)">
<div class="row"><div class="input-group"><label>First Name</label><input type="text" id="fname" placeholder="Dragon" required></div><div class="input-group"><label>Last Name</label><input type="text" id="lname" placeholder="User" required></div></div>
<div class="input-group"><label>Username</label><input type="text" id="username" placeholder="dragon_user" required></div>
<div class="input-group"><label>Email</label><input type="email" id="email" placeholder="user@dragon.host" required></div>
<div class="row"><div class="input-group"><label>Password</label><input type="password" id="password" placeholder="••••••••" required></div><div class="input-group"><label>Confirm</label><input type="password" id="confirm" placeholder="••••••••" required></div></div>
<button type="submit" class="btn-signup"><i class="fas fa-dragon"></i> Create Account</button>
</form>
<div class="footer-links">Already have an account? <a href="/login">Login</a></div>
</div>
<script>
function createSnowflakes(){const c=document.getElementById('snowflakes');const f=['❄','❅','❆','✦'];for(let i=0;i<30;i++){const d=document.createElement('div');d.className='snowflake';d.textContent=f[Math.floor(Math.random()*f.length)];d.style.left=Math.random()*100+'%';d.style.fontSize=(Math.random()*15+8)+'px';d.style.opacity=Math.random()*0.5+0.2;d.style.animationDuration=(Math.random()*10+10)+'s';d.style.animationDelay=(Math.random()*10)+'s';c.appendChild(d)}}
createSnowflakes();
async function handleSignup(e){e.preventDefault();const fname=document.getElementById('fname').value;const lname=document.getElementById('lname').value;const username=document.getElementById('username').value;const email=document.getElementById('email').value;const password=document.getElementById('password').value;const confirm=document.getElementById('confirm').value;if(password!==confirm){alert('Passwords do not match');return}const response=await fetch('/signup',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:`fname=${encodeURIComponent(fname)}&lname=${encodeURIComponent(lname)}&username=${encodeURIComponent(username)}&email=${encodeURIComponent(email)}&password=${encodeURIComponent(password)}&confirm_password=${encodeURIComponent(confirm)}`});const data=await response.json();if(data.status==='success'){alert('Account created successfully!');window.location.href=data.url}else{alert('Error: '+(data.msg||'Signup failed'))}}
</script>
</body>
</html>
'''

HTML_DASHBOARD = '''
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<title>Dragon Host - Dashboard</title>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
<style>
*{margin:0;padding:0;box-sizing:border-box}
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&family=Rajdhani:wght@400;600;700&display=swap');
:root{--dragon-blue:#00B4D8;--dragon-cyan:#00E5FF;--dragon-dark:#0A1628;--dragon-white:#FFFFFF;--dragon-gray:#8E9AAF}
body{background:var(--dragon-dark);color:var(--dragon-white);font-family:'Rajdhani',sans-serif;min-height:100vh;padding:20px}
body::before{content:'';position:fixed;top:0;left:0;width:100%;height:100%;background:radial-gradient(ellipse at 20% 50%,rgba(0,180,216,0.1) 0%,transparent 50%),radial-gradient(ellipse at 80% 50%,rgba(0,229,255,0.05) 0%,transparent 50%);pointer-events:none;z-index:0}
.snowflakes{position:fixed;top:0;left:0;width:100%;height:100%;pointer-events:none;z-index:999;overflow:hidden}
.snowflake{position:absolute;top:-10px;color:white;font-size:1em;opacity:0.8;animation:fall linear infinite}
@keyframes fall{0%{transform:translateY(-10px) rotate(0deg);opacity:0.8}100%{transform:translateY(100vh) rotate(360deg);opacity:0.2}}
.topbar{background:rgba(10,22,40,0.95);backdrop-filter:blur(20px);border-bottom:2px solid var(--dragon-blue);padding:12px 20px;display:flex;justify-content:space-between;align-items:center;position:sticky;top:0;z-index:1000}
.logo-box{display:flex;align-items:center;gap:12px}
.logo-icon{width:45px;height:45px;background:linear-gradient(135deg,var(--dragon-blue),var(--dragon-cyan));border-radius:12px;display:flex;align-items:center;justify-content:center;font-size:22px;color:white;box-shadow:0 0 30px rgba(0,180,216,0.3)}
.logo-text{font-family:'Orbitron',monospace;font-weight:900;font-size:18px;background:linear-gradient(135deg,var(--dragon-blue),var(--dragon-cyan));-webkit-background-clip:text;-webkit-text-fill-color:transparent}
.btn{background:linear-gradient(135deg,var(--dragon-blue),#0077B6);border:none;border-radius:8px;padding:8px 16px;color:white;font-weight:700;cursor:pointer;transition:all 0.3s;font-family:'Rajdhani',sans-serif}
.btn:hover{transform:translateY(-2px);box-shadow:0 8px 30px rgba(0,180,216,0.5)}
.container{max-width:1200px;margin:0 auto;padding:20px 15px;position:relative;z-index:1}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:24px}
@media(max-width:600px){.stats{grid-template-columns:repeat(2,1fr)}}
.stat{background:rgba(20,30,50,0.8);border:1px solid rgba(0,180,216,0.15);border-radius:12px;padding:14px;text-align:center}
.stat-value{font-family:'Orbitron',monospace;font-size:22px;font-weight:900}
.stat-value.blue{color:var(--dragon-blue)}
.stat-value.cyan{color:var(--dragon-cyan)}
.stat-value.gold{color:#FFD700}
.stat-label{font-size:11px;color:var(--dragon-gray);text-transform:uppercase;letter-spacing:1px;margin-top:4px}
.btn-create{width:100%;padding:14px;background:linear-gradient(135deg,var(--dragon-blue),#0077B6);border:none;border-radius:12px;color:white;font-family:'Orbitron',monospace;font-weight:700;font-size:16px;cursor:pointer;transition:all 0.3s;margin-bottom:20px;box-shadow:0 4px 30px rgba(0,180,216,0.3)}
.btn-create:hover{transform:translateY(-3px);box-shadow:0 8px 50px rgba(0,180,216,0.5)}
.section-title{font-family:'Orbitron',monospace;font-size:18px;color:var(--dragon-cyan);margin:20px 0 15px;border-bottom:1px solid rgba(0,180,216,0.1);padding-bottom:10px}
.servers-grid{display:grid;grid-template-columns:1fr;gap:16px}
@media(min-width:768px){.servers-grid{grid-template-columns:repeat(2,1fr)}}
@media(min-width:1024px){.servers-grid{grid-template-columns:repeat(3,1fr)}}
.server-card{background:rgba(15,25,45,0.95);border:1px solid rgba(0,180,216,0.1);border-radius:14px;padding:18px;transition:all 0.3s}
.server-card:hover{border-color:var(--dragon-blue);transform:translateY(-4px);box-shadow:0 10px 40px rgba(0,180,216,0.15)}
.server-name{font-family:'Orbitron',monospace;font-weight:700;font-size:15px;margin-bottom:8px;color:var(--dragon-cyan)}
.server-info{font-size:12px;color:var(--dragon-gray);margin-bottom:4px}
.server-info i{color:var(--dragon-blue);width:18px}
.status-badge{padding:4px 12px;border-radius:20px;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:1px;display:inline-block}
.status-running{background:rgba(0,229,255,0.15);color:var(--dragon-cyan);border:1px solid rgba(0,229,255,0.2)}
.status-stopped{background:rgba(255,0,0,0.15);color:#FF4444;border:1px solid rgba(255,0,0,0.2)}
.server-actions{display:flex;gap:8px;margin-top:12px;flex-wrap:wrap}
.btn-sm{padding:5px 12px;font-size:11px;border-radius:6px;border:none;font-weight:700;cursor:pointer;transition:all 0.2s}
.btn-sm:active{transform:scale(0.9)}
.btn-start{background:rgba(0,229,255,0.15);color:var(--dragon-cyan);border:1px solid rgba(0,229,255,0.2)}
.btn-stop{background:rgba(255,0,0,0.15);color:#FF4444;border:1px solid rgba(255,0,0,0.2)}
.btn-restart{background:rgba(255,165,0,0.15);color:#FFA500;border:1px solid rgba(255,165,0,0.2)}
.btn-delete{background:rgba(255,0,0,0.1);color:#FF4444;border:1px solid rgba(255,0,0,0.1)}
.upload-area{background:rgba(15,25,45,0.95);border:2px dashed rgba(0,180,216,0.3);border-radius:14px;padding:30px;text-align:center;margin-bottom:20px;transition:all 0.3s}
.upload-area:hover{border-color:var(--dragon-blue);background:rgba(0,180,216,0.05)}
.upload-area i{font-size:48px;color:var(--dragon-blue);opacity:0.5;margin-bottom:15px;display:block}
.upload-area p{color:var(--dragon-gray)}
.file-input{display:none}
.btn-upload{background:linear-gradient(135deg,var(--dragon-blue),#0077B6);border:none;border-radius:8px;padding:10px 24px;color:white;font-weight:700;cursor:pointer;transition:all 0.3s;font-family:'Rajdhani',sans-serif;margin-top:10px}
.btn-upload:hover{transform:translateY(-2px);box-shadow:0 8px 30px rgba(0,180,216,0.5)}
.files-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:12px}
.file-card{background:rgba(15,25,45,0.8);border:1px solid rgba(0,180,216,0.1);border-radius:10px;padding:12px;text-align:center;transition:all 0.3s}
.file-card:hover{border-color:var(--dragon-blue)}
.file-card i{font-size:28px;color:var(--dragon-blue);display:block;margin-bottom:8px}
.file-card .name{font-size:11px;color:var(--dragon-white);word-break:break-all}
.file-card .size{font-size:9px;color:var(--dragon-gray)}
.file-card .actions{display:flex;gap:5px;justify-content:center;margin-top:8px}
.file-card .actions button{background:rgba(255,255,255,0.05);border:none;border-radius:4px;color:var(--dragon-gray);padding:3px 8px;cursor:pointer;font-size:10px;transition:all 0.2s}
.file-card .actions button:hover{color:var(--dragon-white);background:rgba(0,180,216,0.2)}
.file-card .actions .delete:hover{color:#FF4444}
.modal{display:none;position:fixed;top:0;left:0;width:100%;height:100%;background:rgba(0,0,0,0.85);backdrop-filter:blur(10px);z-index:9999;align-items:center;justify-content:center;padding:20px}
.modal.active{display:flex}
.modal-content{background:rgba(15,25,45,0.98);border:1px solid rgba(0,180,216,0.2);border-radius:20px;padding:30px;max-width:450px;width:100%}
.modal-title{font-family:'Orbitron',monospace;font-weight:700;font-size:20px;text-align:center;margin-bottom:20px;color:var(--dragon-cyan)}
.modal-title i{color:var(--dragon-blue)}
.modal-input{width:100%;padding:14px 18px;background:rgba(255,255,255,0.05);border:1px solid rgba(0,180,216,0.15);border-radius:10px;color:white;font-family:'Rajdhani',sans-serif;font-size:15px;margin-bottom:14px;outline:none}
.modal-input:focus{border-color:var(--dragon-blue)}
.modal-label{font-size:12px;color:var(--dragon-gray);text-transform:uppercase;letter-spacing:1px;display:block;margin-bottom:5px}
.modal-actions{display:flex;gap:10px;margin-top:20px}
.modal-actions .btn-modal{flex:1;padding:14px;border:none;border-radius:10px;font-weight:700;font-size:15px;cursor:pointer}
.btn-confirm{background:linear-gradient(135deg,var(--dragon-blue),#0077B6);color:white}
.btn-cancel{background:rgba(255,255,255,0.05);color:var(--dragon-gray);border:1px solid rgba(255,255,255,0.05)}
.spinner{display:inline-block;width:20px;height:20px;border:2px solid rgba(0,180,216,0.2);border-top:2px solid var(--dragon-blue);border-radius:50%;animation:spin 0.8s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.toast{position:fixed;bottom:20px;left:50%;transform:translateX(-50%);background:rgba(15,25,45,0.95);backdrop-filter:blur(10px);border:1px solid rgba(0,180,216,0.2);border-radius:12px;padding:14px 24px;color:white;font-weight:600;z-index:99999;display:none;align-items:center;gap:12px}
.water-effect{position:fixed;bottom:0;left:0;width:100%;height:100px;background:linear-gradient(180deg,transparent,rgba(0,180,216,0.05));pointer-events:none;z-index:0;animation:wave 4s ease-in-out infinite}
@keyframes wave{0%,100%{transform:translateY(0)}50%{transform:translateY(-10px)}}
.en{display:inline}.ar{display:none}.lang-ar .en{display:none}.lang-ar .ar{display:inline}
</style>
</head>
<body id="mainBody">
<div class="snowflakes" id="snowflakes"></div>
<div class="water-effect"></div>
<header class="topbar">
<div class="logo-box"><div class="logo-icon"><i class="fas fa-dragon"></i></div><div class="logo-text">DRAGON HOST</div></div>
<div style="display:flex;gap:10px;">
<button class="btn" onclick="location.href='/logout'"><i class="fas fa-sign-out-alt"></i> Logout</button>
</div>
</header>
<main class="container">
<h1 style="font-family:'Orbitron',monospace;font-size:24px;margin-bottom:20px;color:var(--dragon-cyan);">
<i class="fas fa-dragon" style="color:var(--dragon-blue);"></i> Welcome, <span style="color:var(--dragon-blue);">{{ user.fname }}</span>
</h1>
<div class="stats">
<div class="stat"><div class="stat-value blue" id="totalServers">0</div><div class="stat-label">Servers</div></div>
<div class="stat"><div class="stat-value cyan" id="onlineServers">0</div><div class="stat-label">Online</div></div>
<div class="stat"><div class="stat-value gold" id="serverLimit">0</div><div class="stat-label">Limit</div></div>
<div class="stat"><div class="stat-value" id="serverStatus" style="color:var(--dragon-gray);">DRAGON</div><div class="stat-label">Status</div></div>
</div>
<button class="btn-create" onclick="openModal()"><i class="fas fa-plus-circle"></i> Create New Server</button>
<div class="upload-area" onclick="document.getElementById('fileInput').click()">
<i class="fas fa-cloud-upload-alt"></i>
<p>Click here to upload files</p>
<input type="file" id="fileInput" class="file-input" multiple onchange="uploadFiles(this)">
</div>
<div id="serversList"><div style="text-align:center;padding:40px 0;color:var(--dragon-gray);"><i class="fas fa-dragon" style="font-size:40px;color:var(--dragon-blue);opacity:0.3;margin-bottom:15px;display:block;"></i><p>Loading servers...</p><div class="spinner" style="margin-top:15px;"></div></div></div>
<div class="section-title"><i class="fas fa-folder"></i> My Files</div>
<div id="filesList"><div style="text-align:center;padding:20px;color:var(--dragon-gray);"><i class="fas fa-folder-open" style="font-size:30px;color:var(--dragon-blue);opacity:0.3;display:block;margin-bottom:10px;"></i><p>No files uploaded yet</p></div></div>
</main>
<div class="modal" id="createModal"><div class="modal-content"><div class="modal-title"><i class="fas fa-dragon"></i> New Server</div>
<label class="modal-label">Server Name</label><input class="modal-input" id="srvName" placeholder="Example: MyServer" type="text">
<label class="modal-label">Username</label><input class="modal-input" id="srvUser" placeholder="Example: admin" type="text">
<label class="modal-label">Password</label><input class="modal-input" id="srvPass" placeholder="Strong password" type="text">
<label class="modal-label">Days</label><input class="modal-input" id="srvDays" placeholder="Example: 30" type="number" value="30">
<div class="modal-actions"><button class="btn-modal btn-cancel" onclick="closeModal()">Cancel</button><button class="btn-modal btn-confirm" onclick="createServer()">Create</button></div></div></div>
<div class="toast" id="toast"><i class="fas fa-check-circle" style="color:var(--dragon-blue);"></i><span id="toastMsg">Success!</span></div>
<script>
function createSnowflakes(){const c=document.getElementById('snowflakes');const f=['❄','❅','❆','✦'];for(let i=0;i<40;i++){const d=document.createElement('div');d.className='snowflake';d.textContent=f[Math.floor(Math.random()*f.length)];d.style.left=Math.random()*100+'%';d.style.fontSize=(Math.random()*18+8)+'px';d.style.opacity=Math.random()*0.6+0.2;d.style.animationDuration=(Math.random()*10+10)+'s';d.style.animationDelay=(Math.random()*10)+'s';c.appendChild(d)}}
createSnowflakes();

function showToast(msg, error=false){const t=document.getElementById('toast'), m=document.getElementById('toastMsg'), i=t.querySelector('i');m.textContent=msg;i.className=error?'fas fa-exclamation-circle':'fas fa-check-circle';t.style.display='flex';setTimeout(()=>t.style.display='none',3000);}
function openModal(){document.getElementById('createModal').classList.add('active');}
function closeModal(){document.getElementById('createModal').classList.remove('active');}

async function createServer(){const name=document.getElementById('srvName').value.trim();const username=document.getElementById('srvUser').value.trim()||'admin';const password=document.getElementById('srvPass').value.trim()||'Dragon@2024';const days=parseInt(document.getElementById('srvDays').value)||30;if(!name){showToast('Please enter server name',true);return;}closeModal();showToast('Creating server...');try{const r=await fetch('/add',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name,username,password,days})});const d=await r.json();if(d.status==='success'){showToast('Server created successfully');loadServers();}else{showToast('Error: '+d.msg,true);}}catch(e){showToast('Connection error',true);}}

async function loadServers(){try{const r=await fetch('/servers'), d=await r.json(), list=document.getElementById('serversList'), servers=d.servers||[];document.getElementById('totalServers').textContent=servers.length;document.getElementById('onlineServers').textContent=servers.filter(s=>s.online).length;document.getElementById('serverLimit').textContent=d.limit||1;if(servers.length===0){list.innerHTML='<div style="text-align:center;padding:40px 0;color:var(--dragon-gray);"><i class="fas fa-dragon" style="font-size:40px;color:var(--dragon-blue);opacity:0.2;display:block;margin-bottom:15px;"></i><p>No servers found</p></div>';return;}let html='<div class="servers-grid">';servers.forEach(s=>{const statusClass=s.online?'running':'stopped';const statusText=s.online?'Online':'Offline';html+=`<div class="server-card"><div style="display:flex;justify-content:space-between;align-items:start;"><div><div class="server-name">${s.name}</div><div class="server-info"><i class="fas fa-user"></i> ${s.username||'admin'}</div><div class="server-info"><i class="fas fa-calendar"></i> ${s.expires_at?s.expires_at.split('T')[0]:'N/A'}</div></div><div><span class="status-badge status-${statusClass}">${statusText}</span></div></div><div class="server-actions"><button class="btn-sm btn-start" onclick="serverAction('${s.folder}','start')"><i class="fas fa-play"></i></button><button class="btn-sm btn-stop" onclick="serverAction('${s.folder}','stop')"><i class="fas fa-stop"></i></button><button class="btn-sm btn-restart" onclick="serverAction('${s.folder}','restart')"><i class="fas fa-sync"></i></button><button class="btn-sm btn-delete" onclick="deleteServer('${s.folder}')"><i class="fas fa-trash"></i></button></div></div>`;});html+='</div>';list.innerHTML=html;}catch(e){showToast('Error loading servers',true);}}

async function serverAction(folder, action){try{const r=await fetch(`/server/action/${folder}/${action}`,{method:'POST'});const d=await r.json();if(d.status==='success'||d.status==='started'||d.status==='stopped'){showToast(`Server ${action}ed successfully`);loadServers();}else{showToast('Error: '+d.msg,true);}}catch(e){showToast('Connection error',true);}}

async function deleteServer(folder){if(!confirm('Are you sure you want to delete this server?'))return;try{const r=await fetch(`/server/delete/${folder}`,{method:'POST'});const d=await r.json();if(d.status==='success'||d.status==='deleted'){showToast('Server deleted');loadServers();}else{showToast('Error: '+d.msg,true);}}catch(e){showToast('Connection error',true);}}

async function loadFiles(){try{const r=await fetch('/files'), d=await r.json(), list=document.getElementById('filesList'), files=d.files||[];if(files.length===0){list.innerHTML='<div style="text-align:center;padding:20px;color:var(--dragon-gray);"><i class="fas fa-folder-open" style="font-size:30px;color:var(--dragon-blue);opacity:0.3;display:block;margin-bottom:10px;"></i><p>No files uploaded yet</p></div>';return;}let html='<div class="files-grid">';files.forEach(f=>{const size=(f.size/1024).toFixed(1);html+=`<div class="file-card"><i class="fas fa-file"></i><div class="name">${f.name}</div><div class="size">${size} KB</div><div class="actions"><a href="/files/${f.name}" download><button><i class="fas fa-download"></i></button></a><button class="delete" onclick="deleteFile('${f.name}')"><i class="fas fa-trash"></i></button></div></div>`;});html+='</div>';list.innerHTML=html;}catch(e){console.error('Error loading files');}}

async function uploadFiles(input){const files=input.files;if(!files.length)return;showToast('Uploading files...');for(let file of files){const formData=new FormData();formData.append('file',file);try{const r=await fetch('/upload',{method:'POST',body:formData});await r.json();}catch(e){}}showToast('Files uploaded successfully');loadFiles();input.value='';}

async function deleteFile(filename){if(!confirm(`Delete ${filename}?`))return;try{const r=await fetch(`/delete-file/${filename}`,{method:'POST'});const d=await r.json();if(d.status==='success'){showToast('File deleted');loadFiles();}else{showToast('Error deleting file',true);}}catch(e){showToast('Connection error',true);}}

document.addEventListener('DOMContentLoaded',()=>{loadServers();loadFiles();});
setInterval(loadServers,10000);
document.getElementById('createModal').addEventListener('click',function(e){if(e.target===this)closeModal();});
</script>
</body>
</html>
'''

HTML_ADMIN_PANEL = '''
<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no"><title>Dragon Host - Admin</title>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
<style>
*{margin:0;padding:0;box-sizing:border-box}
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&family=Rajdhani:wght@400;600;700&display=swap');
:root{--dragon-blue:#00B4D8;--dragon-cyan:#00E5FF;--dragon-dark:#0A1628;--dragon-white:#FFFFFF;--dragon-gray:#8E9AAF}
body{background:var(--dragon-dark);color:var(--dragon-white);font-family:'Rajdhani',sans-serif;min-height:100vh;padding:20px}
.snowflakes{position:fixed;top:0;left:0;width:100%;height:100%;pointer-events:none;z-index:999;overflow:hidden}
.snowflake{position:absolute;top:-10px;color:white;font-size:1em;opacity:0.8;animation:fall linear infinite}
@keyframes fall{0%{transform:translateY(-10px) rotate(0deg);opacity:0.8}100%{transform:translateY(100vh) rotate(360deg);opacity:0.2}}
.topbar{background:rgba(10,22,40,0.95);backdrop-filter:blur(20px);border-bottom:2px solid var(--dragon-blue);padding:12px 20px;display:flex;justify-content:space-between;align-items:center;position:sticky;top:0;z-index:1000}
.logo-box{display:flex;align-items:center;gap:12px}
.logo-icon{width:45px;height:45px;background:linear-gradient(135deg,var(--dragon-blue),var(--dragon-cyan));border-radius:12px;display:flex;align-items:center;justify-content:center;font-size:22px;color:white;box-shadow:0 0 30px rgba(0,180,216,0.3)}
.logo-text{font-family:'Orbitron',monospace;font-weight:900;font-size:18px;background:linear-gradient(135deg,var(--dragon-blue),var(--dragon-cyan));-webkit-background-clip:text;-webkit-text-fill-color:transparent}
.btn{background:linear-gradient(135deg,var(--dragon-blue),#0077B6);border:none;border-radius:8px;padding:8px 16px;color:white;font-weight:700;cursor:pointer;transition:all 0.3s;font-family:'Rajdhani',sans-serif}
.btn:hover{transform:translateY(-2px);box-shadow:0 8px 30px rgba(0,180,216,0.5)}
.container{max-width:1200px;margin:0 auto;padding:20px 15px}
.admin-stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:24px}
@media(max-width:600px){.admin-stats{grid-template-columns:repeat(2,1fr)}}
.stat{background:rgba(20,30,50,0.8);border:1px solid rgba(0,180,216,0.15);border-radius:12px;padding:14px;text-align:center}
.stat-value{font-family:'Orbitron',monospace;font-size:22px;font-weight:900;color:var(--dragon-cyan)}
.stat-label{font-size:11px;color:var(--dragon-gray);text-transform:uppercase;letter-spacing:1px;margin-top:4px}
.user-card{background:rgba(15,25,45,0.95);border:1px solid rgba(0,180,216,0.1);border-radius:14px;padding:16px;margin-bottom:12px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px}
.user-info h4{font-size:16px;color:var(--dragon-cyan)}
.user-info p{font-size:12px;color:var(--dragon-gray)}
.user-actions{display:flex;gap:8px;flex-wrap:wrap}
.btn-sm{padding:6px 14px;border-radius:6px;border:none;font-weight:700;font-size:11px;cursor:pointer;transition:all 0.2s;font-family:'Rajdhani',sans-serif}
.btn-sm:active{transform:scale(0.95)}
.btn-edit{background:rgba(0,180,216,0.15);color:var(--dragon-blue);border:1px solid rgba(0,180,216,0.2)}
.btn-ban{background:rgba(255,0,0,0.15);color:#FF4444;border:1px solid rgba(255,0,0,0.2)}
.btn-unban{background:rgba(0,229,255,0.15);color:var(--dragon-cyan);border:1px solid rgba(0,229,255,0.2)}
.btn-delete{background:rgba(255,0,0,0.1);color:#FF4444;border:1px solid rgba(255,0,0,0.1)}
.water-effect{position:fixed;bottom:0;left:0;width:100%;height:100px;background:linear-gradient(180deg,transparent,rgba(0,180,216,0.05));pointer-events:none;z-index:0;animation:wave 4s ease-in-out infinite}
@keyframes wave{0%,100%{transform:translateY(0)}50%{transform:translateY(-10px)}}
</style>
</head>
<body>
<div class="snowflakes" id="snowflakes"></div>
<div class="water-effect"></div>
<header class="topbar">
<div class="logo-box"><div class="logo-icon"><i class="fas fa-dragon"></i></div><div class="logo-text">DRAGON HOST</div></div>
<div style="display:flex;gap:10px;"><button class="btn" onclick="location.href='/dashboard'"><i class="fas fa-home"></i> Dashboard</button><button class="btn" onclick="location.href='/logout'"><i class="fas fa-sign-out-alt"></i> Logout</button></div>
</header>
<main class="container"><h1 style="font-family:'Orbitron',monospace;font-size:24px;margin-bottom:20px;color:var(--dragon-cyan);"><i class="fas fa-dragon" style="color:var(--dragon-blue);"></i> Admin Panel</h1>
<div class="admin-stats" id="adminStats"><div class="stat"><div class="stat-value" id="totalUsers">0</div><div class="stat-label">Total Users</div></div><div class="stat"><div class="stat-value" id="totalServers">0</div><div class="stat-label">Total Servers</div></div><div class="stat"><div class="stat-value" id="activeServers">0</div><div class="stat-label">Active Servers</div></div><div class="stat"><div class="stat-value" id="bannedUsers">0</div><div class="stat-label">Banned Users</div></div></div>
<div id="usersList"></div></main>
<script>
function createSnowflakes(){const c=document.getElementById('snowflakes');const f=['❄','❅','❆','✦'];for(let i=0;i<30;i++){const d=document.createElement('div');d.className='snowflake';d.textContent=f[Math.floor(Math.random()*f.length)];d.style.left=Math.random()*100+'%';d.style.fontSize=(Math.random()*15+8)+'px';d.style.opacity=Math.random()*0.5+0.2;d.style.animationDuration=(Math.random()*10+10)+'s';d.style.animationDelay=(Math.random()*10)+'s';c.appendChild(d)}}createSnowflakes();

async function loadAdminStats(){try{const r=await fetch('/admin/stats');const data=await r.json();let totalUsers=0,totalServers=0,activeServers=0,bannedUsers=0;const users=data.users||[];const list=document.getElementById('usersList');list.innerHTML=users.map(u=>{totalUsers++;totalServers+=u.srv_count||0;activeServers+=u.active_srvs||0;if(u.status==='banned')bannedUsers++;return `<div class="user-card"><div class="user-info"><h4>${u.fname}</h4><p>${u.email} • ${u.srv_count||0} servers • Limit: ${u.server_limit||1}</p><p style="margin-top:4px;"><span style="color:${u.status==='active'?'var(--dragon-cyan)':'#FF4444'}">${u.status}</span>${u.role==='admin'?' • Admin':''}</p></div><div class="user-actions"><button class="btn-sm btn-edit" onclick="editUser(${u.id})">Edit</button>${u.status==='active'?`<button class="btn-sm btn-ban" onclick="toggleBan(${u.id},'banned')">Ban</button>`:`<button class="btn-sm btn-unban" onclick="toggleBan(${u.id},'active')">Unban</button>`}<button class="btn-sm btn-delete" onclick="deleteUser(${u.id})">Delete</button><button class="btn-sm btn-edit" onclick="location.href='/admin/manage-user/${u.id}'">Servers</button></div></div>`}).join('');document.getElementById('totalUsers').textContent=totalUsers;document.getElementById('totalServers').textContent=totalServers;document.getElementById('activeServers').textContent=activeServers;document.getElementById('bannedUsers').textContent=bannedUsers;}catch(e){console.error('Error loading admin stats:',e);}}

async function toggleBan(id,status){if(!confirm(`Are you sure you want to ${status==='banned'?'ban':'unban'} this user?`))return;try{await fetch('/admin/user/update',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:id,status:status,role:'free',limit:1})});loadAdminStats();}catch(e){alert('Error updating user');}}

async function editUser(id){const newLimit=prompt('Enter new server limit:');if(newLimit===null)return;try{await fetch('/admin/user/update',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:id,status:'active',role:'free',limit:parseInt(newLimit)||1})});loadAdminStats();}catch(e){alert('Error updating user');}}

async function deleteUser(id){if(!confirm('Are you sure you want to delete this user and all their servers? This cannot be undone!'))return;try{await fetch(`/admin/delete-user/${id}`,{method:'POST'});loadAdminStats();}catch(e){alert('Error deleting user');}}

document.addEventListener('DOMContentLoaded',loadAdminStats);setInterval(loadAdminStats,10000);
</script>
</body>
</html>
'''

HTML_ADMIN_MANAGE_USER = '''
<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no"><title>Dragon Host - Manage User</title>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
<style>
*{margin:0;padding:0;box-sizing:border-box}
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&family=Rajdhani:wght@400;600;700&display=swap');
:root{--dragon-blue:#00B4D8;--dragon-cyan:#00E5FF;--dragon-dark:#0A1628;--dragon-white:#FFFFFF;--dragon-gray:#8E9AAF}
body{background:var(--dragon-dark);color:var(--dragon-white);font-family:'Rajdhani',sans-serif;min-height:100vh;padding:20px}
.snowflakes{position:fixed;top:0;left:0;width:100%;height:100%;pointer-events:none;z-index:999;overflow:hidden}
.snowflake{position:absolute;top:-10px;color:white;font-size:1em;opacity:0.8;animation:fall linear infinite}
@keyframes fall{0%{transform:translateY(-10px) rotate(0deg);opacity:0.8}100%{transform:translateY(100vh) rotate(360deg);opacity:0.2}}
.topbar{background:rgba(10,22,40,0.95);backdrop-filter:blur(20px);border-bottom:2px solid var(--dragon-blue);padding:12px 20px;display:flex;justify-content:space-between;align-items:center;position:sticky;top:0;z-index:1000}
.logo-box{display:flex;align-items:center;gap:12px}
.logo-icon{width:45px;height:45px;background:linear-gradient(135deg,var(--dragon-blue),var(--dragon-cyan));border-radius:12px;display:flex;align-items:center;justify-content:center;font-size:22px;color:white;box-shadow:0 0 30px rgba(0,180,216,0.3)}
.logo-text{font-family:'Orbitron',monospace;font-weight:900;font-size:18px;background:linear-gradient(135deg,var(--dragon-blue),var(--dragon-cyan));-webkit-background-clip:text;-webkit-text-fill-color:transparent}
.btn{background:linear-gradient(135deg,var(--dragon-blue),#0077B6);border:none;border-radius:8px;padding:8px 16px;color:white;font-weight:700;cursor:pointer;transition:all 0.3s;font-family:'Rajdhani',sans-serif}
.btn:hover{transform:translateY(-2px);box-shadow:0 8px 30px rgba(0,180,216,0.5)}
.container{max-width:1200px;margin:0 auto;padding:20px 15px}
.user-header{background:rgba(15,25,45,0.95);border:1px solid rgba(0,180,216,0.15);border-radius:14px;padding:20px;margin-bottom:20px;text-align:center}
.user-header h2{color:var(--dragon-cyan);font-family:'Orbitron',monospace}
.user-header p{color:var(--dragon-gray);margin-top:5px}
.server-card{background:rgba(15,25,45,0.95);border:1px solid rgba(0,180,216,0.1);border-radius:14px;padding:16px;margin-bottom:12px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px}
.server-info h4{color:var(--dragon-cyan)}
.server-info p{font-size:12px;color:var(--dragon-gray)}
.status-badge{padding:4px 12px;border-radius:20px;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:1px;display:inline-block}
.status-running{background:rgba(0,229,255,0.15);color:var(--dragon-cyan);border:1px solid rgba(0,229,255,0.2)}
.status-stopped{background:rgba(255,0,0,0.15);color:#FF4444;border:1px solid rgba(255,0,0,0.2)}
.status-suspended{background:rgba(255,165,0,0.15);color:#FFA500;border:1px solid rgba(255,165,0,0.2)}
.server-actions{display:flex;gap:8px;flex-wrap:wrap}
.btn-sm{padding:6px 12px;border-radius:6px;border:none;font-weight:700;font-size:11px;cursor:pointer;transition:all 0.2s;font-family:'Rajdhani',sans-serif}
.btn-sm:active{transform:scale(0.95)}
.btn-suspend{background:rgba(255,165,0,0.15);color:#FFA500;border:1px solid rgba(255,165,0,0.2)}
.btn-unsuspend{background:rgba(0,229,255,0.15);color:var(--dragon-cyan);border:1px solid rgba(0,229,255,0.2)}
.btn-delete{background:rgba(255,0,0,0.1);color:#FF4444;border:1px solid rgba(255,0,0,0.1)}
.btn-files{background:rgba(0,180,216,0.15);color:var(--dragon-blue);border:1px solid rgba(0,180,216,0.2)}
.water-effect{position:fixed;bottom:0;left:0;width:100%;height:100px;background:linear-gradient(180deg,transparent,rgba(0,180,216,0.05));pointer-events:none;z-index:0;animation:wave 4s ease-in-out infinite}
@keyframes wave{0%,100%{transform:translateY(0)}50%{transform:translateY(-10px)}}
.empty{text-align:center;padding:40px 0;color:var(--dragon-gray)}
</style>
</head>
<body>
<div class="snowflakes" id="snowflakes"></div>
<div class="water-effect"></div>
<header class="topbar"><div class="logo-box"><div class="logo-icon"><i class="fas fa-dragon"></i></div><div class="logo-text">DRAGON HOST</div></div><div style="display:flex;gap:10px;"><button class="btn" onclick="location.href='/admin/panel'"><i class="fas fa-arrow-left"></i> Back</button><button class="btn" onclick="location.href='/logout'"><i class="fas fa-sign-out-alt"></i> Logout</button></div></header>
<main class="container">
<div class="user-header"><h2><i class="fas fa-user"></i> {{ user.fname }}</h2><p>{{ user.email }} • {{ user.role }} • Status: {{ user.status }}</p></div>
<div id="serversList">
{% if servers %}
{% for s in servers %}
<div class="server-card"><div class="server-info"><h4>{{ s.name }}</h4><p>Folder: {{ s.folder }} • Status: <span class="status-badge status-{{ s.status }}">{{ s.status }}</span></p><p>Username: {{ s.username }} • Expires: {{ s.expires_at[:10] if s.expires_at else 'N/A' }}</p></div><div class="server-actions"><button class="btn-sm btn-files" onclick="location.href='/admin/files/{{ s.folder }}'">Files</button>{% if s.status == 'suspended' %}<button class="btn-sm btn-unsuspend" onclick="toggleSuspend('{{ s.id }}', 'active')">Unsuspend</button>{% else %}<button class="btn-sm btn-suspend" onclick="toggleSuspend('{{ s.id }}', 'suspended')">Suspend</button>{% endif %}<button class="btn-sm btn-delete" onclick="deleteServer('{{ s.id }}')">Delete</button></div></div>
{% endfor %}
{% else %}<div class="empty"><i class="fas fa-dragon" style="font-size:40px;color:var(--dragon-blue);opacity:0.3;display:block;margin-bottom:15px;"></i><p>No servers found for this user</p></div>{% endif %}
</div>
</main>
<script>
function createSnowflakes(){const c=document.getElementById('snowflakes');const f=['❄','❅','❆','✦'];for(let i=0;i<30;i++){const d=document.createElement('div');d.className='snowflake';d.textContent=f[Math.floor(Math.random()*f.length)];d.style.left=Math.random()*100+'%';d.style.fontSize=(Math.random()*15+8)+'px';d.style.opacity=Math.random()*0.5+0.2;d.style.animationDuration=(Math.random()*10+10)+'s';d.style.animationDelay=(Math.random()*10)+'s';c.appendChild(d)}}createSnowflakes();
async function toggleSuspend(serverId,status){const action=status==='suspended'?'Suspend':'Unsuspend';if(!confirm(`Are you sure you want to ${action} this server?`))return;try{const r=await fetch(`/admin/suspend-server/${serverId}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({status:status})});const data=await r.json();if(data.status==='success'){location.reload();}else{alert('Error: '+(data.msg||'Failed to update server'));}}catch(e){alert('Error updating server');}}
async function deleteServer(serverId){if(!confirm('Are you sure you want to delete this server? This cannot be undone!'))return;try{const r=await fetch(`/admin/delete-server/${serverId}`,{method:'POST'});const data=await r.json();if(data.status==='deleted'){location.reload();}else{alert('Error deleting server');}}catch(e){alert('Error deleting server');}}
</script>
</body>
</html>
'''

# ==================== المسارات ====================

@app.route('/')
def home():
    return HTML_INDEX

@app.route('/login')
def login_page():
    return HTML_LOGIN

@app.route('/signup')
def signup_page():
    return HTML_SIGNUP

@app.route('/dashboard')
@login_required
def dashboard():
    user = find_user_by_id(session['user_id'])
    return HTML_DASHBOARD.replace('{{ user.fname }}', user['fname'] if user else 'User')

@app.route('/admin/panel')
@admin_required
def admin_panel():
    return HTML_ADMIN_PANEL

@app.route('/admin/manage-user/<int:uid>')
@admin_required
def admin_manage_user(uid):
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
    servers = db.execute('SELECT * FROM servers WHERE user_id=?', (uid,)).fetchall()
    db.close()
    
    html = HTML_ADMIN_MANAGE_USER
    html = html.replace('{{ user.fname }}', user['fname'] if user else 'User')
    html = html.replace('{{ user.email }}', user['email'] if user else '')
    html = html.replace('{{ user.role }}', user['role'] if user else 'free')
    html = html.replace('{{ user.status }}', user['status'] if user else 'active')
    
    server_html = ''
    for s in servers:
        server_html += f'''
        <div class="server-card">
            <div class="server-info">
                <h4>{s['name']}</h4>
                <p>Folder: {s['folder']} • Status: <span class="status-badge status-{s['status']}">{s['status']}</span></p>
                <p>Username: {s['username'] or ''} • Expires: {s['expires_at'][:10] if s['expires_at'] else 'N/A'}</p>
            </div>
            <div class="server-actions">
                <button class="btn-sm btn-files" onclick="location.href='/admin/files/{s['folder']}'">Files</button>
                {'<button class="btn-sm btn-unsuspend" onclick="toggleSuspend('+str(s['id'])+', \'active\')">Unsuspend</button>' if s['server_status'] == 'suspended' else '<button class="btn-sm btn-suspend" onclick="toggleSuspend('+str(s['id'])+', \'suspended\')">Suspend</button>'}
                <button class="btn-sm btn-delete" onclick="deleteServer({s['id']})">Delete</button>
            </div>
        </div>
        '''
    
    if not server_html:
        server_html = '<div class="empty"><i class="fas fa-dragon" style="font-size:40px;color:var(--dragon-blue);opacity:0.3;display:block;margin-bottom:15px;"></i><p>No servers found for this user</p></div>'
    
    html = html.replace('{% if servers %}', '').replace('{% for s in servers %}', '').replace('{% endfor %}', '').replace('{% else %}', '').replace('{% endif %}', '')
    
    # إدراج الخوادم داخل القسم المناسب
    start = html.find('<div id="serversList">')
    end = html.find('</div>', start)
    if start != -1 and end != -1:
        html = html[:start] + '<div id="serversList">' + server_html + html[end:]
    
    return html

# ==================== نقاط API ====================

@app.route('/login', methods=['POST'])
def login_post():
    email = request.form.get('email')
    pwd = request.form.get('password')
    user = find_user_by_email_or_username(email)
    if user and verify_password(pwd, user['password']):
        session['user_id'] = user['id']
        session['user_name'] = user['fname']
        session['is_admin'] = user['is_admin']
        db = get_db()
        db.execute('UPDATE users SET last_login=? WHERE id=?', (datetime.now().isoformat(), user['id']))
        db.commit()
        db.close()
        return jsonify({'status': 'success', 'url': '/dashboard'})
    return jsonify({'status': 'error', 'msg': 'Invalid credentials!'}), 401

@app.route('/signup', methods=['POST'])
def signup_post():
    fname = request.form.get('fname')
    lname = request.form.get('lname')
    username = request.form.get('username')
    email = request.form.get('email')
    pwd = request.form.get('password')
    cpwd = request.form.get('confirm_password')
    if pwd != cpwd:
        return jsonify({'status': 'error', 'msg': 'Passwords do not match!'}), 400
    db = get_db()
    existing = db.execute('SELECT id FROM users WHERE email=? OR username=?', (email, username)).fetchone()
    if existing:
        db.close()
        return jsonify({'status': 'error', 'msg': 'Email or Username already taken!'}), 400
    db.execute('INSERT INTO users (fname, lname, username, email, password, server_limit) VALUES (?, ?, ?, ?, ?, ?)',
               (fname, lname, username, email, hash_password(pwd), 1))
    db.commit()
    db.close()
    return jsonify({'status': 'success', 'url': '/login'})

@app.route('/logout', methods=['GET'])
def logout_get():
    session.clear()
    return redirect('/login')

@app.route('/servers', methods=['GET'])
@login_required
def servers_get():
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE id=?', (session['user_id'],)).fetchone()
    servers = db.execute('SELECT * FROM servers WHERE user_id=?', (session['user_id'],)).fetchall()
    db.close()
    srvs = []
    for s in servers:
        srvs.append({
            'id': s['id'], 'name': s['name'], 'folder': s['folder'],
            'online': s['status'] == 'running', 'status': s['server_status'],
            'username': s['username'] or '', 'password': s['password'] or '',
            'server_url': s['server_url'] or '', 'expires_at': s['expires_at'] or ''
        })
    return jsonify({'servers': srvs, 'limit': user['server_limit'] if user else 1})

@app.route('/add', methods=['POST'])
@login_required
def add_server():
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE id=?', (session['user_id'],)).fetchone()
    count = db.execute('SELECT COUNT(*) as count FROM servers WHERE user_id=?', (session['user_id'],)).fetchone()
    if count['count'] >= user['server_limit']:
        db.close()
        return jsonify({'status': 'error', 'msg': f"Limit Reached! Max: {user['server_limit']}"})
    data = request.json
    name = data.get('name', 'MyServer')
    username = data.get('username') or f"user_{random.randint(1000,9999)}"
    password = data.get('password') or f"Pass@{random.randint(1000,9999)}"
    days = int(data.get('days', 30))
    folder = f"{name.lower().replace(' ', '_')}_{int(time.time())}"
    expires_at = (datetime.now() + timedelta(days=days)).isoformat()
    db.execute('INSERT INTO servers (user_id, name, folder, username, password, server_url, expires_at) VALUES (?, ?, ?, ?, ?, ?, ?)',
               (session['user_id'], name, folder, username, password, f"/server/{folder}", expires_at))
    server_id = db.lastrowid
    db.commit()
    db.close()
    os.makedirs(os.path.join(UPLOAD_FOLDER, folder), exist_ok=True)
    return jsonify({
        'status': 'success',
        'server': {'id': server_id, 'name': name, 'username': username, 'password': password, 'folder': folder, 'expires_at': expires_at}
    })

@app.route('/server/action/<folder>/<act>', methods=['POST'])
@login_required
def server_action_route(folder, act):
    db = get_db()
    server = db.execute('SELECT * FROM servers WHERE folder=? AND user_id=?', (folder, session['user_id'])).fetchone()
    if not server:
        db.close()
        return jsonify({'status': 'error', 'msg': 'Server not found'})
    if server['server_status'] == 'suspended':
        db.close()
        return jsonify({'status': 'error', 'msg': 'Server suspended by Admin'})
    new_status = 'running' if act in ['start', 'restart'] else 'stopped'
    db.execute('UPDATE servers SET status=? WHERE id=?', (new_status, server['id']))
    db.commit()
    db.close()
    return jsonify({'status': 'success', 'msg': f'Server {act}ed'})

@app.route('/server/delete/<folder>', methods=['POST'])
@login_required
def delete_server_route(folder):
    db = get_db()
    server = db.execute('SELECT * FROM servers WHERE folder=? AND user_id=?', (folder, session['user_id'])).fetchone()
    if not server:
        db.close()
        return jsonify({'status': 'error', 'msg': 'Server not found'})
    db.execute('DELETE FROM servers WHERE id=?', (server['id'],))
    db.commit()
    db.close()
    folder_path = os.path.join(UPLOAD_FOLDER, folder)
    if os.path.exists(folder_path):
        shutil.rmtree(folder_path)
    return jsonify({'status': 'success', 'msg': 'Server deleted'})

@app.route('/upload', methods=['POST'])
@login_required
def upload_file_route():
    if 'file' not in request.files:
        return jsonify({'status': 'error', 'msg': 'No file'}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({'status': 'error', 'msg': 'No file selected'}), 400
    filename = secure_filename(file.filename)
    user_folder = os.path.join(UPLOAD_FOLDER, str(session['user_id']))
    os.makedirs(user_folder, exist_ok=True)
    file_path = os.path.join(user_folder, filename)
    file.save(file_path)
    
    db = get_db()
    db.execute('INSERT INTO files (user_id, filename, filepath, size) VALUES (?, ?, ?, ?)',
               (session['user_id'], filename, file_path, os.path.getsize(file_path)))
    db.commit()
    db.close()
    return jsonify({'status': 'success', 'msg': 'File uploaded', 'filename': filename})

@app.route('/files', methods=['GET'])
@login_required
def list_files_route():
    db = get_db()
    files = db.execute('SELECT * FROM files WHERE user_id=? ORDER BY uploaded_at DESC', (session['user_id'],)).fetchall()
    db.close()
    result = []
    for f in files:
        result.append({
            'name': f['filename'],
            'size': f['size'],
            'modified': f['uploaded_at']
        })
    return jsonify({'files': result})

@app.route('/files/<filename>', methods=['GET'])
@login_required
def download_file_route(filename):
    user_folder = os.path.join(UPLOAD_FOLDER, str(session['user_id']))
    return send_from_directory(user_folder, filename, as_attachment=True)

@app.route('/delete-file/<filename>', methods=['POST'])
@login_required
def delete_file_route(filename):
    user_folder = os.path.join(UPLOAD_FOLDER, str(session['user_id']))
    file_path = os.path.join(user_folder, filename)
    if os.path.exists(file_path):
        os.remove(file_path)
        db = get_db()
        db.execute('DELETE FROM files WHERE user_id=? AND filename=?', (session['user_id'], filename))
        db.commit()
        db.close()
        return jsonify({'status': 'success', 'msg': 'File deleted'})
    return jsonify({'status': 'error', 'msg': 'File not found'}), 404

@app.route('/admin/stats', methods=['GET'])
@admin_required
def admin_stats_route():
    db = get_db()
    users = db.execute('SELECT * FROM users').fetchall()
    servers = db.execute('SELECT * FROM servers').fetchall()
    user_list = []
    for u in users:
        srv_count = db.execute('SELECT COUNT(*) as count FROM servers WHERE user_id=?', (u['id'],)).fetchone()
        active = db.execute('SELECT COUNT(*) as count FROM servers WHERE user_id=? AND status="running"', (u['id'],)).fetchone()
        user_list.append({
            'id': u['id'], 'fname': u['fname'], 'email': u['email'],
            'srv_count': srv_count['count'], 'active_srvs': active['count'],
            'status': u['status'], 'role': u['role'], 'server_limit': u['server_limit']
        })
    db.close()
    return jsonify({'users': user_list})

@app.route('/admin/user/update', methods=['POST'])
@admin_required
def update_user_route():
    data = request.json
    db = get_db()
    db.execute('UPDATE users SET role=?, status=?, server_limit=? WHERE id=?',
               (data['role'], data['status'], data['limit'], data['user_id']))
    db.commit()
    db.close()
    return jsonify({'status': 'success'})

@app.route('/admin/delete-user/<int:uid>', methods=['POST'])
@admin_required
def delete_user_route(uid):
    db = get_db()
    db.execute('DELETE FROM servers WHERE user_id=?', (uid,))
    db.execute('DELETE FROM users WHERE id=?', (uid,))
    db.commit()
    db.close()
    return jsonify({'status': 'deleted'})

@app.route('/admin/suspend-server/<int:sid>', methods=['POST'])
@admin_required
def suspend_server_route(sid):
    data = request.json
    db = get_db()
    db.execute('UPDATE servers SET server_status=? WHERE id=?', (data['status'], sid))
    db.commit()
    db.close()
    return jsonify({'status': 'success'})

@app.route('/admin/delete-server/<int:sid>', methods=['POST'])
@admin_required
def delete_server_admin_route(sid):
    db = get_db()
    server = db.execute('SELECT folder FROM servers WHERE id=?', (sid,)).fetchone()
    if server:
        folder_path = os.path.join(UPLOAD_FOLDER, server['folder'])
        if os.path.exists(folder_path):
            shutil.rmtree(folder_path)
    db.execute('DELETE FROM servers WHERE id=?', (sid,))
    db.commit()
    db.close()
    return jsonify({'status': 'deleted'})

# ==================== نقطة الدخول ====================
if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000, debug=True)