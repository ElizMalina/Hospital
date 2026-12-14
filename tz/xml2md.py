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
    
    # 1. Заголовок и описание
    name = root.findtext('name', default='Без названия')
    md.append(f"# ТЗ: {name.strip()}\n")
    
    md.append("## Описание\n")
    md.append(f"{root.findtext('description', default='').strip()}\n")
    
    md.append("## Предметная область\n")
    md.append(f"{root.findtext('domain', default='').strip()}\n")

    # 2. Функциональные требования (новое)
    fr_section = root.find('functional_requirements')
    if fr_section is not None:
        md.append("## Функциональные требования\n")
        for req in fr_section.findall('requirement'):
            req_id = req.get('id', '')
            desc = req.findtext('description', default='').strip()
            priority = req.findtext('priority', default='').strip()
            md.append(f"- **{req_id}** ({priority}): {desc}")
        md.append("\n")

    # 3. Нефункциональные требования (новое)
    nfr_section = root.find('non_functional_requirements')
    if nfr_section is not None:
        md.append("## Нефункциональные требования\n")
        for req in nfr_section.findall('requirement'):
            req_id = req.get('id', '')
            desc = req.findtext('description', default='').strip()
            priority = req.findtext('priority', default='').strip()
            md.append(f"- **{req_id}** ({priority}): {desc}")
        md.append("\n")

    # 4. Ограничения (новое)
    constraints_section = root.find('constraints')
    if constraints_section is not None:
        md.append("## Ограничения\n")
        for c in constraints_section.findall('constraint'):
            if c.text:
                md.append(f"- {c.text.strip()}")
        md.append("\n")

    # 5. Данные (таблицы)
    md.append("## Данные\n")
    data_section = root.find('data_section')
    
    for table in data_section.findall('table'):
        table_name = table.get('name')
        md.append(f"### Таблица: `{table_name}`\n")
        
        md.append("| Колонка | Тип | Ключ | Nullable | Описание |")
        md.append("| :--- | :--- | :--- | :--- | :--- |")
        
        for col in table.find('columns').findall('column'):
            c_name = col.get('name')
            c_type = col.get('type')
            c_key = col.get('key', '-')
            c_nullable = col.get('nullable', 'true')
            c_desc = col.text.strip() if col.text else ""
            md.append(f"| **{c_name}** | `{c_type}` | {c_key} | {c_nullable} | {c_desc} |")
            
        indexes_el = table.find('indexes')
        if indexes_el is not None:
            md.append("\n**Индексы:**")
            for idx in indexes_el.findall('index'):
                if idx.text:
                    md.append(f"- `{idx.text.strip()}`")
                
        constraints_el = table.find('table_constraints')
        if constraints_el is not None and constraints_el.text:
            md.append("\n**Ограничения:**")
            md.append(f"{constraints_el.text.strip()}")
            
        md.append("\n---\n")
        
    integrity = data_section.findtext('integrity_constraints', default='').strip()
    if integrity:
        md.append("### Общие ограничения целостности\n")
        md.append(f"{integrity}\n")
    
    # 6. Роли
    md.append("## Пользовательские роли\n")
    roles_section = root.find('roles_section')
    if roles_section is not None:
        for role in roles_section.findall('role'):
            r_name = role.findtext('role_name', default='').strip()
            r_resp = role.findtext('responsibility', default='').strip()
            r_count = role.findtext('user_count', default='').strip()
            md.append(f"### {r_name} (Пользователей: {r_count})")
            md.append(f"**Ответственность:** {r_resp}\n")
        
    # 7. UI / API
    md.append("## UI / API\n")
    iface = root.find('interface_section')
    if iface is not None:
        ui_text = iface.findtext('ui', default='').strip()
        api_text = iface.findtext('api', default='').strip()
        md.append(f"- **UI:** {ui_text}")
        md.append(f"- **API:** {api_text}\n")
    
    # 8. Технологии
    md.append("## Технологии разработки\n")
    tech = root.find('tech_stack')
    if tech is not None:
        lang = tech.findtext('language', default='').strip()
        dbms = tech.findtext('dbms', default='').strip()
        libs = tech.findtext('libraries', default='').strip()
        md.append(f"- **Язык программирования:** {lang}")
        md.append(f"- **СУБД:** {dbms}")
        if libs:
            md.append(f"- **Библиотеки:** {libs}")
        md.append("\n")
    
    # 9. Тестирование (обновлено: теперь это вложенная структура)
    md.append("## Тестирование\n")
    testing_el = root.find('testing')
    if testing_el is not None:
        # 9.1 Ручные сценарии
        manual_scenarios = testing_el.find('manual_scenarios')
        if manual_scenarios is not None:
            md.append("### Ручные сценарии\n")
            md.append("| ID | Название | Команда/Действие | Ожидаемый результат |")
            md.append("| :--- | :--- | :--- | :--- |")
            for sc in manual_scenarios.findall('scenario'):
                sc_id = sc.get('id', '')
                sc_name = sc.findtext('name', default='').strip()
                sc_cmd = sc.findtext('command', default='').strip()
                sc_exp = sc.findtext('expected', default='').strip()
                md.append(f"| {sc_id} | {sc_name} | `{sc_cmd}` | {sc_exp} |")
            md.append("\n")
        
        # 9.2 Автоматические тесты (примечание)
        auto_note = testing_el.findtext('automated_note', default='').strip()
        if auto_note:
            md.append("### Автоматические тесты\n")
            md.append(f"{auto_note}\n")

    # Сохранение
    with open(md_file, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
        
    print(f"Успешно! Markdown сохранен в файл {md_file}")

if __name__ == "__main__":
    xml_to_md("spec.xml", "README_TZ.md")