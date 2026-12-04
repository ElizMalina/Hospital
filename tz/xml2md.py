import xml.etree.ElementTree as ET
import os

def xml_to_md(xml_file, md_file):
    if not os.path.exists(xml_file):
        print(f"Ошибка: файл {xml_file} не найден.")
        return

    try:
        tree = ET.parse(xml_file)
        root = tree.getroot()
    except ET.ParseError as e:
        print(f"Ошибка парсинга XML: {e}")
        return

    md = []
    
    # Заголовок и описание
    md.append(f"# ТЗ: {root.find('name').text.strip()}\n")
    md.append("## Описание\n")
    md.append(f"{root.find('description').text.strip()}\n")
    md.append("## Предметная область\n")
    md.append(f"{root.find('domain').text.strip()}\n")
    
    # Данные (Детализация таблиц)
    md.append("## Данные\n")
    data_section = root.find('data_section')
    
    for table in data_section.findall('table'):
        table_name = table.get('name')
        md.append(f"### Таблица: `{table_name}`\n")
        
        # Заголовки Markdown-таблицы
        md.append("| Колонка | Тип | Ключ | Nullable | Описание |")
        md.append("| :--- | :--- | :--- | :--- | :--- |")
        
        # Строки
        for col in table.find('columns').findall('column'):
            name = col.get('name')
            ctype = col.get('type')
            key = col.get('key', '-')
            nullable = col.get('nullable', 'true')
            desc = col.text.strip() if col.text else ""
            md.append(f"| **{name}** | `{ctype}` | {key} | {nullable} | {desc} |")
            
        # Индексы
        indexes_el = table.find('indexes')
        if indexes_el is not None:
            md.append("\n**Индексы:**")
            for idx in indexes_el.findall('index'):
                md.append(f"- `{idx.text.strip()}`")
                
        # Ограничения таблицы
        constraints_el = table.find('table_constraints')
        if constraints_el is not None:
            md.append("\n**Ограничения:**")
            md.append(f"{constraints_el.text.strip()}")
            
        md.append("\n---\n")
        
    integrity = data_section.find('integrity_constraints').text.strip()
    md.append("### Общие ограничения целостности\n")
    md.append(f"{integrity}\n")
    
    # Роли
    md.append("## Пользовательские роли\n")
    roles_section = root.find('roles_section')
    for role in roles_section.findall('role'):
        name = role.find('role_name').text.strip()
        resp = role.find('responsibility').text.strip()
        count = role.find('user_count').text.strip()
        md.append(f"### {name} (Пользователей: {count})")
        md.append(f"**Ответственность:** {resp}\n")
        
    # UI / API
    md.append("## UI / API\n")
    iface = root.find('interface_section')
    md.append(f"- **UI:** {iface.find('ui').text.strip()}")
    md.append(f"- **API:** {iface.find('api').text.strip()}\n")
    
    # Технологии
    md.append("## Технологии разработки\n")
    tech = root.find('tech_stack')
    md.append(f"- **Язык программирования:** {tech.find('language').text.strip()}")
    md.append(f"- **СУБД:** {tech.find('dbms').text.strip()}\n")
    
    # Тестирование
    md.append("## Тестирование\n")
    md.append(f"{root.find('testing').text.strip()}\n")

    # Сохранение
    with open(md_file, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
        
    print(f"Успешно! Markdown сохранен в файл {md_file}")

if __name__ == "__main__":
    xml_to_md("spec.xml", "README_TZ.md")