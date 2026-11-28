import os

BOT_TOKEN = os.getenv('BOT_TOKEN')
OWNER_ID = int(os.getenv('OWNER_ID') or '0')

# На хостинге с подключённым постоянным томом база будет храниться в /data.
# Если /data недоступна (например, локальный запуск на Mac), используется
# обычный файл в папке проекта.
_default_db = '/data/zapchasti_plus.db' if os.path.isdir('/data') else 'zapchasti_plus.db'
DB_NAME = os.getenv('DB_NAME', _default_db)

# Переменные рабочей среды задаются в панели хостинга.
OPERATOR_NAME = os.getenv('OPERATOR_NAME', 'ИП — укажите ФИО')
OPERATOR_CONTACT = os.getenv('OPERATOR_CONTACT', 'укажите контакт оператора')
POLICY_URL = os.getenv('POLICY_URL', '')
BOT_USERNAME = os.getenv('BOT_USERNAME', 'ZapchastiPlusTogliattiBot')
