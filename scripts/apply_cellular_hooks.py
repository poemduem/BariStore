#!/usr/bin/env python3
"""Idempotently applies the minimal Cellular Refresh hooks onto any upstream
barismd/BariStore tree:
  1. Sets REPOSITORY (and advances VERSION if needed) in baristore/__init__.py
  2. Appends the 1-line patch_app hook to baristore/app.py
  3. Inserts <script defer src="page/cellular.js"></script> in baristore/page/index.html
  4. Overlays Cellular Refresh UI translations into every baristore/lang/*.json
  5. Removes upstream-only workflows from .github/workflows/
"""

import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEEP_WORKFLOWS = {"release.yml", "sync-cellular.yml"}

APP_HOOK = "\nfrom . import cellular as _cellular\n_cellular.patch_app(globals())\n"
SCRIPT_TAG = '<script defer src="page/cellular.js"></script>'

ENGLISH = {
    "Cellular refresh": "Cellular refresh",
    "Automatically toggle mobile data via Shortcuts when off Wi-Fi.": "Automatically toggle mobile data via Shortcuts when off Wi-Fi.",
    "Turn Off shortcut": "Turn Off shortcut",
    "Turn On shortcut": "Turn On shortcut",
    "Turn Off delay": "Turn Off delay",
    "Turn On delay": "Turn On delay",
    "Reset defaults": "Reset defaults",
    "Make two Shortcuts (TurnOffData and TurnOnData) that toggle Cellular Data and open {0}.": "Make two Shortcuts (TurnOffData and TurnOnData) that toggle Cellular Data and open {0}.",
    "Name of the shortcut in the Shortcuts app.": "Name of the shortcut in the Shortcuts app.",
    "Seconds to wait after running the shortcut.": "Seconds to wait after running the shortcut.",
    "Save": "Save",
}

TRANSLATIONS = {
    "ar": {
        "Cellular refresh": "التحديث عبر البيانات الخلوية",
        "Automatically toggle mobile data via Shortcuts when off Wi-Fi.": "تشغيل وإيقاف البيانات الخلوية تلقائياً عبر الاختصارات عند عدم الاتصال بـ Wi-Fi.",
        "Turn Off shortcut": "اختصار الإيقاف",
        "Turn On shortcut": "اختصار التشغيل",
        "Turn Off delay": "مهلة الإيقاف",
        "Turn On delay": "مهلة التشغيل",
        "Reset defaults": "إعادة الافتراضي",
        "Make two Shortcuts (TurnOffData and TurnOnData) that toggle Cellular Data and open {0}.": "أنشئ اختصارين (TurnOffData وTurnOnData) لتبديل البيانات الخلوية وفتح {0}.",
        "Name of the shortcut in the Shortcuts app.": "اسم الاختصار في تطبيق الاختصارات.",
        "Seconds to wait after running the shortcut.": "عدد الثواني للانتظار بعد تشغيل الاختصار.",
        "Save": "حفظ",
    },
    "es": {
        "Cellular refresh": "Actualización por datos móviles",
        "Automatically toggle mobile data via Shortcuts when off Wi-Fi.": "Activa y desactiva automáticamente los datos móviles mediante Atajos sin Wi-Fi.",
        "Turn Off shortcut": "Atajo para desactivar",
        "Turn On shortcut": "Atajo para activar",
        "Turn Off delay": "Espera al desactivar",
        "Turn On delay": "Espera al activar",
        "Reset defaults": "Restablecer valores",
        "Make two Shortcuts (TurnOffData and TurnOnData) that toggle Cellular Data and open {0}.": "Crea dos Atajos (TurnOffData y TurnOnData) que alternen Datos móviles y abran {0}.",
        "Name of the shortcut in the Shortcuts app.": "Nombre del atajo en la app Atajos.",
        "Seconds to wait after running the shortcut.": "Segundos de espera tras ejecutar el atajo.",
        "Save": "Guardar",
    },
    "fr": {
        "Cellular refresh": "Actualisation sur données cellulaires",
        "Automatically toggle mobile data via Shortcuts when off Wi-Fi.": "Active et désactive automatiquement les données cellulaires via Raccourcis hors Wi-Fi.",
        "Turn Off shortcut": "Raccourci de désactivation",
        "Turn On shortcut": "Raccourci d’activation",
        "Turn Off delay": "Délai de désactivation",
        "Turn On delay": "Délai d’activation",
        "Reset defaults": "Réinitialiser les réglages",
        "Make two Shortcuts (TurnOffData and TurnOnData) that toggle Cellular Data and open {0}.": "Créez deux raccourcis (TurnOffData et TurnOnData) qui basculent les données cellulaires et ouvrent {0}.",
        "Name of the shortcut in the Shortcuts app.": "Nom du raccourci dans l’app Raccourcis.",
        "Seconds to wait after running the shortcut.": "Secondes d’attente après l’exécution du raccourci.",
        "Save": "Enregistrer",
    },
    "ja": {
        "Cellular refresh": "モバイル通信で更新",
        "Automatically toggle mobile data via Shortcuts when off Wi-Fi.": "Wi-Fi接続外ではショートカットでモバイルデータ通信を自動で切り替えます。",
        "Turn Off shortcut": "オフにするショートカット",
        "Turn On shortcut": "オンにするショートカット",
        "Turn Off delay": "オフ後の待機時間",
        "Turn On delay": "オン後の待機時間",
        "Reset defaults": "デフォルトに戻す",
        "Make two Shortcuts (TurnOffData and TurnOnData) that toggle Cellular Data and open {0}.": "モバイルデータ通信を切り替えて{0}を開く2つのショートカット（TurnOffDataとTurnOnData）を作成してください。",
        "Name of the shortcut in the Shortcuts app.": "ショートカットAppでのショートカット名。",
        "Seconds to wait after running the shortcut.": "ショートカット実行後に待機する秒数。",
        "Save": "保存",
    },
    "nl": {
        "Cellular refresh": "Vernieuwen via mobiel netwerk",
        "Automatically toggle mobile data via Shortcuts when off Wi-Fi.": "Schakel mobiele data automatisch in en uit via Opdrachten zonder wifi.",
        "Turn Off shortcut": "Opdracht voor uitschakelen",
        "Turn On shortcut": "Opdracht voor inschakelen",
        "Turn Off delay": "Wachttijd na uitschakelen",
        "Turn On delay": "Wachttijd na inschakelen",
        "Reset defaults": "Herstel standaardwaarden",
        "Make two Shortcuts (TurnOffData and TurnOnData) that toggle Cellular Data and open {0}.": "Maak twee Opdrachten (TurnOffData en TurnOnData) die Mobiele data schakelen en {0} openen.",
        "Name of the shortcut in the Shortcuts app.": "Naam van de opdracht in de Opdrachten-app.",
        "Seconds to wait after running the shortcut.": "Aantal seconden om te wachten na het uitvoeren van de opdracht.",
        "Save": "Bewaar",
    },
    "pt": {
        "Cellular refresh": "Atualização por dados móveis",
        "Automatically toggle mobile data via Shortcuts when off Wi-Fi.": "Alterna automaticamente os dados móveis pelos Atalhos quando fora do Wi-Fi.",
        "Turn Off shortcut": "Atalho para desativar",
        "Turn On shortcut": "Atalho para ativar",
        "Turn Off delay": "Espera ao desativar",
        "Turn On delay": "Espera ao ativar",
        "Reset defaults": "Redefinir padrões",
        "Make two Shortcuts (TurnOffData and TurnOnData) that toggle Cellular Data and open {0}.": "Crie dois Atalhos (TurnOffData e TurnOnData) que alternem os Dados Celulares e abram o {0}.",
        "Name of the shortcut in the Shortcuts app.": "Nome do atalho no app Atalhos.",
        "Seconds to wait after running the shortcut.": "Segundos para aguardar após executar o atalho.",
        "Save": "Salvar",
    },
    "ru": {
        "Cellular refresh": "Обновление по сотовой сети",
        "Automatically toggle mobile data via Shortcuts when off Wi-Fi.": "Автоматически переключать сотовые данные через Команды без Wi-Fi.",
        "Turn Off shortcut": "Команда отключения",
        "Turn On shortcut": "Команда включения",
        "Turn Off delay": "Задержка отключения",
        "Turn On delay": "Задержка включения",
        "Reset defaults": "Сбросить по умолчанию",
        "Make two Shortcuts (TurnOffData and TurnOnData) that toggle Cellular Data and open {0}.": "Создайте две Команды (TurnOffData и TurnOnData), которые переключают сотовые данные и открывают {0}.",
        "Name of the shortcut in the Shortcuts app.": "Название команды в приложении Команды.",
        "Seconds to wait after running the shortcut.": "Сколько секунд ждать после запуска команды.",
        "Save": "Сохранить",
    },
    "tr": {
        "Cellular refresh": "Hücresel yenileme",
        "Automatically toggle mobile data via Shortcuts when off Wi-Fi.": "Wi-Fi yokken Kestirmeler ile hücresel veriyi otomatik açıp kapatır.",
        "Turn Off shortcut": "Kapatma kestirmesi",
        "Turn On shortcut": "Açma kestirmesi",
        "Turn Off delay": "Kapatma gecikmesi",
        "Turn On delay": "Açma gecikmesi",
        "Reset defaults": "Varsayılanları sıfırla",
        "Make two Shortcuts (TurnOffData and TurnOnData) that toggle Cellular Data and open {0}.": "Hücresel Veriyi açıp kapatan ve {0} uygulamasını açan iki Kestirme (TurnOffData ve TurnOnData) oluşturun.",
        "Name of the shortcut in the Shortcuts app.": "Kestirmeler uygulamasındaki kestirme adı.",
        "Seconds to wait after running the shortcut.": "Kestirme çalıştıktan sonra beklenecek saniye.",
        "Save": "Kaydet",
    },
    "vi": {
        "Cellular refresh": "Làm mới qua dữ liệu di động",
        "Automatically toggle mobile data via Shortcuts when off Wi-Fi.": "Tự động bật/tắt dữ liệu di động qua Phím tắt khi không có Wi-Fi.",
        "Turn Off shortcut": "Phím tắt tắt dữ liệu",
        "Turn On shortcut": "Phím tắt bật dữ liệu",
        "Turn Off delay": "Độ trễ khi tắt",
        "Turn On delay": "Độ trễ khi bật",
        "Reset defaults": "Đặt lại mặc định",
        "Make two Shortcuts (TurnOffData and TurnOnData) that toggle Cellular Data and open {0}.": "Tạo hai Phím tắt (TurnOffData và TurnOnData) để bật/tắt Dữ liệu di động và mở {0}.",
        "Name of the shortcut in the Shortcuts app.": "Tên phím tắt trong ứng dụng Phím tắt.",
        "Seconds to wait after running the shortcut.": "Số giây chờ sau khi chạy phím tắt.",
        "Save": "Lưu",
    },
    "zh-Hant": {
        "Cellular refresh": "行動網路重新整理",
        "Automatically toggle mobile data via Shortcuts when off Wi-Fi.": "未連接 Wi-Fi 時透過捷徑自動切換行動數據。",
        "Turn Off shortcut": "關閉捷徑",
        "Turn On shortcut": "開啟捷徑",
        "Turn Off delay": "關閉等待時間",
        "Turn On delay": "開啟等待時間",
        "Reset defaults": "重置預設值",
        "Make two Shortcuts (TurnOffData and TurnOnData) that toggle Cellular Data and open {0}.": "請建立兩個捷徑（TurnOffData 與 TurnOnData）以切換行動數據並打開 {0}。",
        "Name of the shortcut in the Shortcuts app.": "捷徑 App 中的捷徑名稱。",
        "Seconds to wait after running the shortcut.": "執行捷徑後等待的秒數。",
        "Save": "儲存",
    },
    "zh": {
        "Cellular refresh": "蜂窝网络刷新",
        "Automatically toggle mobile data via Shortcuts when off Wi-Fi.": "未连接 Wi-Fi 时通过快捷指令自动切换蜂窝数据。",
        "Turn Off shortcut": "关闭快捷指令",
        "Turn On shortcut": "开启快捷指令",
        "Turn Off delay": "关闭等待时间",
        "Turn On delay": "开启等待时间",
        "Reset defaults": "恢复默认设置",
        "Make two Shortcuts (TurnOffData and TurnOnData) that toggle Cellular Data and open {0}.": "请创建两个快捷指令（TurnOffData 和 TurnOnData）以切换蜂窝数据并打开 {0}。",
        "Name of the shortcut in the Shortcuts app.": "快捷指令 App 中的快捷指令名称。",
        "Seconds to wait after running the shortcut.": "运行快捷指令后等待的秒数。",
        "Save": "保存",
    },
}


def ver_key(v):
    m = re.match(r"(\d+)\.(\d+)\.(\d+)(?:-[a-z]+\.?(\d+))?$", (v or "").strip())
    if not m:
        return (0, 0, 0, (0, 0))
    a, b, c, pre = m.groups()
    return (int(a), int(b), int(c), (0, int(pre)) if pre else (1, 0))


def patch_init(before_ver="", upstream_ver="", repo=""):
    path = os.path.join(ROOT, "baristore", "__init__.py")
    with open(path, encoding="utf-8") as f:
        src = f.read()
    cur_m = re.search(r'^VERSION = "([^"]+)"', src, re.M)
    target = upstream_ver or (cur_m.group(1) if cur_m else before_ver)
    if before_ver and ver_key(target) <= ver_key(before_ver):
        m = re.match(r"(\d+)\.(\d+)\.(\d+)", before_ver)
        if m:
            a, b, c = map(int, m.groups())
            target = f"{a}.{b}.{c + 1}"
    if target:
        src = re.sub(r'^VERSION = "[^"]+"', f'VERSION = "{target}"', src, count=1, flags=re.M)
    if repo:
        src = re.sub(r'^REPOSITORY = "[^"]+"', f'REPOSITORY = "{repo}"', src, count=1, flags=re.M)
    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    return target


def patch_app_py():
    path = os.path.join(ROOT, "baristore", "app.py")
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if "_cellular.patch_app(globals())" not in src:
        if not src.endswith("\n"):
            src += "\n"
        src += APP_HOOK
        with open(path, "w", encoding="utf-8") as f:
            f.write(src)


def patch_index_html():
    path = os.path.join(ROOT, "baristore", "page", "index.html")
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if "page/cellular.js" not in src:
        boot = '<script defer src="page/boot.js"></script>'
        if boot not in src:
            raise RuntimeError("Could not find boot.js script tag in index.html")
        src = src.replace(boot, SCRIPT_TAG + "\n" + boot, 1)
        with open(path, "w", encoding="utf-8") as f:
            f.write(src)


def patch_lang_catalogs():
    for path in sorted(glob.glob(os.path.join(ROOT, "baristore", "lang", "*.json"))):
        code = os.path.basename(path)[:-5]
        entries = TRANSLATIONS.get(code, ENGLISH)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        changed = False
        for k, v in entries.items():
            if k not in data:
                data[k] = v
                changed = True
        if changed:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                f.write("\n")


def clean_workflows():
    wf_dir = os.path.join(ROOT, ".github", "workflows")
    if not os.path.isdir(wf_dir):
        return
    for name in os.listdir(wf_dir):
        if name.endswith((".yml", ".yaml")) and name not in KEEP_WORKFLOWS:
            os.remove(os.path.join(wf_dir, name))


def main():
    before_ver = sys.argv[1] if len(sys.argv) > 1 else ""
    upstream_ver = sys.argv[2] if len(sys.argv) > 2 else ""
    repo = sys.argv[3] if len(sys.argv) > 3 else ""
    version = patch_init(before_ver, upstream_ver, repo)
    patch_app_py()
    patch_index_html()
    patch_lang_catalogs()
    clean_workflows()
    print(f"Applied Cellular Refresh hooks cleanly (VERSION={version}, REPOSITORY={repo or 'unchanged'})")


if __name__ == "__main__":
    main()
