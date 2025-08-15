#!/usr/bin/env python3
"""
Система загрузки отчетов Wildberries в Google Sheets
"""
import requests
import zipfile
import io
import base64
import os
from googleapiclient.discovery import build
from google.oauth2.service_account import Credentials
from pathlib import Path
from dotenv import load_dotenv

# Загружаем переменные окружения из .env файла
load_dotenv()

# Конфигурация из переменных окружения
WB_API_TOKEN = os.getenv('WB_API_TOKEN')
WB_API_URL = os.getenv('WB_API_URL', 'https://documents-api.wildberries.ru/api/v1/documents/list')
DOCUMENT_CATEGORY = os.getenv('DOCUMENT_CATEGORY', 'Weekly implementation report')
GOOGLE_SERVICE_ACCOUNT_PATH = os.getenv('GOOGLE_SERVICE_ACCOUNT_PATH', 'fluent-tea-469013-i8-cbc724a4417b.json')
SOURCE_SPREADSHEET_ID = os.getenv('SOURCE_SPREADSHEET_ID')
USER_NAME = os.getenv('USER_NAME', 'Пользователь')

class WildberriesReports:
    def __init__(self):
        # Проверяем обязательные переменные окружения
        if not WB_API_TOKEN:
            raise ValueError("Не указан токен авторизации WB_API_TOKEN в .env файле")
        if not SOURCE_SPREADSHEET_ID:
            raise ValueError("Не указан ID таблицы SOURCE_SPREADSHEET_ID в .env файле")
        if not os.path.exists(GOOGLE_SERVICE_ACCOUNT_PATH):
            raise ValueError(f"Файл сервисного аккаунта не найден: {GOOGLE_SERVICE_ACCOUNT_PATH}")
        # Настройка API клиентов
        self.wb_headers = {'Authorization': f'Bearer {WB_API_TOKEN}'}
        
        # Настройка Google Sheets
        credentials = Credentials.from_service_account_file(
            GOOGLE_SERVICE_ACCOUNT_PATH,
            scopes=['https://www.googleapis.com/auth/spreadsheets', 
                   'https://www.googleapis.com/auth/drive']
        )
        self.sheets_service = build('sheets', 'v4', credentials=credentials)
        self.drive_service = build('drive', 'v3', credentials=credentials)
    
    def get_documents_list(self, service_names=None):
        """Получает список документов из API"""
        response = requests.get(WB_API_URL, headers=self.wb_headers)
        response.raise_for_status()
        
        data = response.json()['data']['documents']
        
        # Фильтруем по категории
        filtered = [doc for doc in data if doc.get('category') == DOCUMENT_CATEGORY]
        
        # Фильтруем по номерам отчетов если указаны
        if service_names:
            filtered = [doc for doc in filtered if doc.get('serviceName') in service_names]
        
        return filtered
    
    def download_document(self, service_name):
        """Скачивает документ по serviceName"""
        url = WB_API_URL.replace('/list', '/download')
        download_url = f"{url}?serviceName={service_name}&extension=zip"
        
        response = requests.get(download_url, headers=self.wb_headers)
        response.raise_for_status()
        
        # Если API вернул JSON с содержимым в base64
        if 'application/json' in response.headers.get('content-type', ''):
            json_data = response.json()
            if 'data' in json_data and 'document' in json_data['data']:
                return base64.b64decode(json_data['data']['document'])
        
        return response.content
    
    def extract_zip_data(self, zip_data):
        """Извлекает данные из ZIP архива"""
        extracted_data = []
        
        with zipfile.ZipFile(io.BytesIO(zip_data), 'r') as zip_file:
            for file_name in zip_file.namelist():
                if file_name.endswith('/'):
                    continue
                
                file_content = zip_file.read(file_name)
                file_ext = Path(file_name).suffix.lower()
                
                # Пропускаем бинарные файлы
                if file_ext in ['.pdf', '.sig']:
                    continue
                
                # Обрабатываем вложенные ZIP
                if file_ext == '.zip':
                    nested_data = self.extract_zip_data(file_content)
                    extracted_data.extend(nested_data)
                    continue
                
                # Парсим текстовые файлы
                try:
                    # Пробуем разные кодировки
                    text_content = None
                    for encoding in ['utf-8', 'cp1251', 'utf-8-sig']:
                        try:
                            text_content = file_content.decode(encoding)
                            break
                        except UnicodeDecodeError:
                            continue
                    
                    if text_content:
                        # Простой парсинг - разбиваем на строки
                        lines = [line.strip() for line in text_content.split('\n') if line.strip()]
                        if lines:
                            extracted_data.append(lines)
                except:
                    # Если не получилось распарсить, добавляем как есть
                    extracted_data.append([f"Файл: {file_name}", f"Размер: {len(file_content)} байт"])
        
        return extracted_data
    
    def create_table_copy(self, new_name):
        """Создает копию таблицы"""
        copy_body = {'name': new_name}
        copied_file = self.drive_service.files().copy(
            fileId=SOURCE_SPREADSHEET_ID,
            body=copy_body
        ).execute()
        return copied_file['id']
    
    def create_worksheet(self, table_id, sheet_name):
        """Создает новый лист в таблице"""
        request_body = {
            'requests': [{
                'addSheet': {
                    'properties': {
                        'title': sheet_name,
                        'gridProperties': {'rowCount': 1000, 'columnCount': 26}
                    }
                }
            }]
        }
        
        try:
            self.sheets_service.spreadsheets().batchUpdate(
                spreadsheetId=table_id,
                body=request_body
            ).execute()
        except Exception as e:
            if 'already exists' not in str(e).lower():
                raise
    
    def upload_data_to_sheet(self, table_id, sheet_name, data):
        """Загружает данные на лист"""
        if not data:
            return
        
        # Преобразуем данные в формат для Google Sheets
        sheet_data = []
        for item in data:
            if isinstance(item, list):
                sheet_data.extend([[cell] for cell in item])
            else:
                sheet_data.append([str(item)])
        
        if not sheet_data:
            return
        
        range_name = f"{sheet_name}!A1:A{len(sheet_data)}"
        
        request_body = {
            'values': sheet_data,
            'majorDimension': 'ROWS'
        }
        
        self.sheets_service.spreadsheets().values().update(
            spreadsheetId=table_id,
            range=range_name,
            valueInputOption='RAW',
            body=request_body
        ).execute()
    
    def process_reports(self, service_names=None, create_copy=True, max_reports=5):
        """Основная функция обработки отчетов"""
        import time
        
        print("🚀 Начало обработки отчетов Wildberries")
        
        # Получаем список документов
        documents = self.get_documents_list(service_names)
        
        # Ограничиваем количество отчетов если не указаны конкретные
        if not service_names and len(documents) > max_reports:
            documents = documents[:max_reports]
            print(f"📋 Ограничиваем до {max_reports} отчетов (найдено: {len(self.get_documents_list())})")
        else:
            print(f"📋 Найдено документов: {len(documents)}")
        
        if not documents:
            print("❌ Документы не найдены")
            return
        
        # Определяем таблицу для работы
        if create_copy:
            table_name = f"Отчеты Wildberries - {USER_NAME}"
            table_id = self.create_table_copy(table_name)
            print(f"📊 Создана копия таблицы: {table_name}")
        else:
            table_id = SOURCE_SPREADSHEET_ID
            print(f"📊 Используем существующую таблицу")
        
        # Обрабатываем каждый документ
        for i, doc in enumerate(documents):
            service_name = doc.get('serviceName')
            if not service_name:
                continue
            
            print(f"⬇️ Скачиваем отчет: {service_name}")
            
            try:
                # Скачиваем ZIP архив
                zip_data = self.download_document(service_name)
                
                # Извлекаем данные
                extracted_data = self.extract_zip_data(zip_data)
                
                if extracted_data:
                    # Извлекаем номер отчета
                    report_number = service_name.split('-')[-1] if '-' in service_name else service_name
                    sheet_name = f"Отчет_{report_number}"
                    
                    # Создаем лист и загружаем данные
                    self.create_worksheet(table_id, sheet_name)
                    self.upload_data_to_sheet(table_id, sheet_name, extracted_data)
                    
                    print(f"✅ Отчет {report_number} загружен")
                else:
                    print(f"⚠️ Нет данных в отчете {service_name}")
                    
            except Exception as e:
                print(f"❌ Ошибка обработки {service_name}: {e}")
                continue
            
            # Добавляем задержку между запросами
            if i < len(documents) - 1:
                time.sleep(1)
        
        # Формируем URL таблицы
        table_url = f"https://docs.google.com/spreadsheets/d/{table_id}/edit"
        print(f"🎉 Готово! Ссылка на таблицу: {table_url}")
        
        return table_id, table_url


def main():
    """Главная функция"""
    # Создаем экземпляр класса
    wb_reports = WildberriesReports()
    
    # Примеры использования:
    
    # 1. Загрузить 5 последних отчетов в существующую таблицу (по умолчанию)
    wb_reports.process_reports(create_copy=False, max_reports=5)
    
    # 2. Загрузить конкретные отчеты
    # wb_reports.process_reports(['390017929', '362828379'], create_copy=False)
    
    # 3. Создать копию таблицы (если есть место на Google Drive)
    # wb_reports.process_reports(create_copy=True, max_reports=5)


if __name__ == "__main__":
    main()