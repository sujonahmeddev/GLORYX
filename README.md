# GLORYX — Termux-এ চালানোর নির্দেশনা

এই প্রজেক্টের বর্তমান `main.py` চালালে টার্মিনালে একটি wizard খুলবে। এটি চালাতে Android ফোনে **Termux** এবং ইন্টারনেট সংযোগ লাগবে।

> **গুরুত্বপূর্ণ:** বর্তমানে `main.py`-এর `create_web_app()` ফাংশনটি কোথাও চালু করা হয়নি, তাই এই নির্দেশনায় শুধু terminal wizard/bot চালানোর পদ্ধতি আছে। Web dashboard চালু করার নির্দেশনা নয়। `templates/`-এ HTML পেজও নেই।
>
> Bot চালালে এটি বাইরের game/service-এর সঙ্গে যোগাযোগের চেষ্টা করবে। নেটওয়ার্ক, server বা game-এর protocol/version বদলালে কিছু feature কাজ নাও করতে পারে।

## ১. Termux প্রস্তুত করুন

Termux F-Droid বা অফিসিয়াল Termux GitHub release থেকে ইনস্টল করে খুলুন, তারপর চালান:

```bash
pkg update -y && pkg upgrade -y
pkg install -y python git clang make pkg-config libffi openssl
```

## ২. Repository নামিয়ে নিন

```bash
git clone https://github.com/sujonahmeddev/GLORYX.git
cd GLORYX
```

## ৩. Python environment ও dependencies ইনস্টল করুন

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install aiohttp requests httpx google-play-scraper pycryptodome protobuf-decoder "protobuf>=7.35.1" urllib3
```

প্রতিবার নতুন Termux session-এ চালানোর আগে project folder-এ গিয়ে environment সক্রিয় করুন:

```bash
cd GLORYX
source .venv/bin/activate
```

## ৪. চালু করুন

```bash
python main.py
```

স্ক্রিনের নির্দেশনা অনুসরণ করুন। Wizard-এ `1` বা `2` দিলে নতুন account তৈরির flow শুরু হবে; এর জন্য প্রয়োজনীয় account তথ্য ও region/guild সংক্রান্ত prompt আসবে। `3` দিলে `accounts.json` থেকে আগে থাকা account দিয়ে চালানোর চেষ্টা করবে।

আগে থেকে থাকা account-গুলো সরাসরি load করতে চাইলে:

```bash
python main.py --autoload
```

প্রোগ্রাম বন্ধ করতে **Ctrl+C** চাপুন। Android-এ Termux background-এ বন্ধ হয়ে যাওয়ার ঝুঁকি কমাতে দরকার হলে:

```bash
termux-wake-lock
```

শেষ হলে wake lock ছাড়তে:

```bash
termux-wake-unlock
```

## Default admin login

Code-এর default admin username হলো `admin` এবং password হলো `shazz`। `ADMIN_PASSWORD` environment variable সেট করা থাকলে admin password সেটির মান হবে; যেমন:

```bash
ADMIN_PASSWORD='আপনার-নতুন-পাসওয়ার্ড' python main.py
```

নিরাপত্তার জন্য নিজের private copy-তে default password বদলে নিন এবং password শেয়ার করবেন না। তবে মনে রাখবেন, বর্তমান code-এ web server চালু হয় না এবং dashboard/template ফাইলও নেই—তাই এই login তথ্য web dashboard-এ এখন ব্যবহার করা যাবে না।

## Account ও data ফাইল

`accounts.json`, `token_cache.json`, `devices.json` এবং অন্যান্য JSON ফাইলে account-সংক্রান্ত সংবেদনশীল তথ্য থাকতে পারে। এগুলো কাউকে পাঠাবেন না, public repository-তে upload করবেন না, এবং backup শেয়ার করার আগে তথ্য মুছে/ঢেকে নিন। আগে থেকেই থাকা data বদলানোর ঝুঁকি এড়াতে চালানোর আগে নিজের backup রাখুন.

## সমস্যা হলে

- **`ModuleNotFoundError`**: `.venv` সক্রিয় আছে কি না দেখুন (`source .venv/bin/activate`), তারপর উপরের dependency install command আবার চালান।
- **Protobuf runtime version error**: `python -m pip install --upgrade "protobuf>=7.35.1"` চালিয়ে আবার চেষ্টা করুন।
- **কোনো package build/install ব্যর্থ**: `pkg install -y clang make pkg-config libffi openssl` হয়েছে কি না নিশ্চিত করুন; এরপর একই Python dependency command পুনরায় চালান।
- **Connection/login/server error**: ইন্টারনেট সংযোগ এবং সংশ্লিষ্ট service-এর availability যাচাই করুন। Termux-এ সব network/game feature কাজ করবে—এমন নিশ্চয়তা নেই।
- **Web page/dashboard খোলে না**: এই repository-র বর্তমান `main.py` web server শুরু করে না এবং HTML template-ও নেই।
