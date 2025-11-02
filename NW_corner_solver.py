"""
NW_corner_solver.py
Программа-окно на Tkinter, максимально повторяющая демонстрацию из видео.

Особенности (в соответствии с видео):
- Пользователь задаёт количество поставщиков и потребителей.
- Пользователь вводит матрицу стоимостей c_ij, запасы (поставки) и заявки (потребности) вручную.
- Кнопка "Построить таблицу" — рисует таблицу с полями ввода для стоимостей, запасов, заявок.
- После ввода данных можно нажать "Рассчитать" — получить опорное решение методом Северо-Западного Угла.
- Кнопка "Анимация" (и кнопки "Шаг" / "Авто") — пошаговая анимация заполнения опорного решения.
- При несбалансированной системе автоматически добавляется фиктивный поставщик или фиктивный потребитель (обозначается и добавляется с нулевой стоимостью).
- Ячейки, выделенные в процессе решения, подсвечиваются зелёным и остаются зелёными (как в видео).
- Все подписи, сообщения и комментарии — на русском.
- В конце расчёта отображается итоговая стоимость перевозок.

Запуск: python NW_corner_solver.py
Требуется: Python 3.x (tkinter входит в стандартную библиотеку)
"""

import tkinter as tk
from tkinter import ttk, messagebox

# ==========================
# Программа: интерфейс + логика
# ==========================

class NWCornerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Метод северо-западного угла — демонстрация')
        self.geometry('1020x700')
        self.configure(padx=10, pady=10)

        # параметры по умолчанию
        self.num_sup = tk.IntVar(value=3)
        self.num_dem = tk.IntVar(value=3)

        # хранение виджетов и данных
        self.cost_entries = []   # матрица Entry для стоимостей
        self.sup_entries = []    # список Entry для поставок
        self.dem_entries = []    # список Entry для потребностей

        self.cell_rect = []      # id прямоугольников на Canvas
        self.alloc_text = []     # id текста с выделениями
        self.cost_text_ids = []  # id текста стоимости (не использую для редактирования)
        self.supply_text_ids = []
        self.demand_text_ids = []
        self.green_cells = set() # множество координат (i,j) которые подсвечены зелёным

        # для анимации
        self._steps = []
        self._anim_idx = 0
        self._auto_play = False

        self.create_widgets()

    # ------------------ создание интерфейса ------------------
    def create_widgets(self):
        # верхняя панель: ввод размеров
        top_frame = ttk.Frame(self)
        top_frame.grid(row=0, column=0, sticky='w')

        ttk.Label(top_frame, text='Число поставщиков (строки):').grid(row=0, column=0, sticky='w')
        ttk.Entry(top_frame, textvariable=self.num_sup, width=4).grid(row=0, column=1, padx=(4,12))
        ttk.Label(top_frame, text='Число потребителей (столбцы):').grid(row=0, column=2, sticky='w')
        ttk.Entry(top_frame, textvariable=self.num_dem, width=4).grid(row=0, column=3, padx=(4,12))

        ttk.Button(top_frame, text='Построить таблицу', command=self.build_table_from_sizes).grid(row=0, column=4, padx=6)

        # левая панель с кнопками управления
        left = ttk.Frame(self)
        left.grid(row=1, column=0, sticky='n')

        ttk.Button(left, text='Рассчитать (метод NW)', command=self.compute_and_show).grid(row=0, column=0, pady=4, sticky='ew')
        ttk.Button(left, text='Анимация (Авто)', command=self.toggle_auto).grid(row=1, column=0, pady=4, sticky='ew')
        ttk.Button(left, text='Шаг', command=self.step_once).grid(row=2, column=0, pady=4, sticky='ew')
        ttk.Button(left, text='Очистить выделения', command=self.clear_allocations).grid(row=3, column=0, pady=4, sticky='ew')

        ttk.Separator(left, orient='horizontal').grid(row=4, column=0, sticky='ew', pady=8)
        ttk.Label(left, text='Подсказка: заполните все поля, затем нажмите "Рассчитать" или "Анимация".').grid(row=5, column=0)

        # правая часть — холст для таблицы
        right = ttk.Frame(self)
        right.grid(row=1, column=1)
        self.canvas = tk.Canvas(right, width=820, height=600, bg='white')
        self.canvas.pack()

        # статус и итог
        bottom = ttk.Frame(self)
        bottom.grid(row=2, column=0, columnspan=2, sticky='ew', pady=(8,0))
        self.status_label = ttk.Label(bottom, text='Статус: ожидается ввод данных')
        self.status_label.pack(side='left')
        self.total_label = ttk.Label(bottom, text='Итоговая стоимость: —')
        self.total_label.pack(side='right')

        # при старте создаём таблицу по умолчанию
        self.build_table_from_sizes()

    # ------------------ построение таблицы ввода ------------------
    def build_table_from_sizes(self):
        # читаем размеры
        try:
            R = int(self.num_sup.get())
            C = int(self.num_dem.get())
            if R <= 0 or C <= 0:
                raise ValueError
        except Exception:
            messagebox.showerror('Ошибка', 'Размеры должны быть положительными целыми числами')
            return

        # очистка предыдущих структур
        self.cost_entries = [[None]*C for _ in range(R)]
        self.sup_entries = [None]*R
        self.dem_entries = [None]*C
        self.green_cells.clear()
        self._steps = []
        self._anim_idx = 0
        self._auto_play = False
        self.total_label.config(text='Итоговая стоимость: —')
        self.status_label.config(text='Статус: введите стоимости, поставки и потребности')

        # рисуем сетку полей ввода над холстом (используем Canvas для отображения таблицы и надписей)
        self.canvas.delete('all')
        cell_w = 80
        cell_h = 40
        origin_x = 120
        origin_y = 80

        # создаём графические ячейки и помечаем места для Entry (они будут расположены вне canvas, но мы сделаем их поверх canvas)
        # удаляем старые Entry, если они есть — (чтобы не плодить виджеты)
        for child in self.winfo_children():
            # не удаляем основную структуру — только дополнительные Entry, но чтобы не усложнять, мы разместим Entry как отдельные виджеты
            pass

        # создаём ячейки и текст стоимости (изначально пустые - пользователь заполняет)
        self.cell_rect = [[None]*C for _ in range(R)]
        self.alloc_text = [[None]*C for _ in range(R)]
        self.cost_text_ids = [[None]*C for _ in range(R)]
        self.supply_text_ids = [None]*R
        self.demand_text_ids = [None]*C

        # Создаём поля ввода как виджеты Entry, размещаем их прямо на Canvas с помощью create_window
        self.canvas.delete('all')
        
        # Рисуем основную таблицу для стоимостей
        for i in range(R):
            for j in range(C):
                x1 = origin_x + j*cell_w
                y1 = origin_y + i*cell_h
                x2 = x1 + cell_w
                y2 = y1 + cell_h
                rect = self.canvas.create_rectangle(x1, y1, x2, y2, fill='white', outline='black')
                # поле ввода для стоимости
                ent = ttk.Entry(self, width=6)
                ent.insert(0, '0')
                # помещаем Entry поверх Canvas
                self.canvas.create_window((x1+cell_w//2, y1+cell_h//2), window=ent, anchor='center')
                # поле для отображения найденного выделения (число в правом нижнем углу)
                t_alloc = self.canvas.create_text(x2-5, y2-5, anchor='se', text='', font=('Arial', 10, 'bold'))
                self.cell_rect[i][j] = rect
                self.cost_entries[i][j] = ent
                self.alloc_text[i][j] = t_alloc

        # создаём поля ввода поставок СПРАВА от таблицы
        for i in range(R):
            ent = ttk.Entry(self, width=6)
            ent.insert(0, '0')
            x = origin_x + C*cell_w + 50
            y = origin_y + i*cell_h + cell_h/2
            self.canvas.create_window((x, y), window=ent, anchor='center')
            # подпись слева от поля поставки
            self.canvas.create_text(x-30, y, anchor='center', text=f'a{i+1}:')
            self.sup_entries[i] = ent

        # создаём поля ввода потребностей СНИЗУ таблицы
        for j in range(C):
            ent = ttk.Entry(self, width=6)
            ent.insert(0, '0')
            x = origin_x + j*cell_w + cell_w/2
            y = origin_y + R*cell_h + 30
            self.canvas.create_window((x, y), window=ent, anchor='center')
            # подпись сверху от поля потребности
            self.canvas.create_text(x, y-20, anchor='center', text=f'b{j+1}:')
            self.dem_entries[j] = ent

        # Подписи для запасов и заявок
        self.canvas.create_text(origin_x + C*cell_w + 50, origin_y - 20, anchor='center', 
                               text='Запасы (aᵢ):', font=('Arial', 10, 'bold'))
        self.canvas.create_text(origin_x - 40, origin_y + R*cell_h + 30, anchor='center', 
                               text='Заявки (bⱼ):', font=('Arial', 10, 'bold'))

        # кнопка подсказки: пример заполнения
        self.canvas.create_text(origin_x, origin_y-50, anchor='nw', 
                               text='Заполните матрицу стоимостей cᵢⱼ, затем запасы и заявки, нажмите "Рассчитать" или "Анимация"')

    # ------------------ чтение введённых данных ------------------
    def read_input(self):
        # читает матрицу стоимостей, поставки и потребности из Entry
        try:
            R = len(self.cost_entries)
            C = len(self.cost_entries[0])
            costs = [[0]*C for _ in range(R)]
            for i in range(R):
                for j in range(C):
                    val = self.cost_entries[i][j].get()
                    costs[i][j] = int(val)
            supplies = [int(e.get()) for e in self.sup_entries]
            demands = [int(e.get()) for e in self.dem_entries]
            return costs, supplies, demands
        except Exception:
            messagebox.showerror('Ошибка', 'Пожалуйста, проверьте, что все поля заполнены целыми числами')
            return None

    # ------------------ проверка баланса ------------------
    def balance_check_and_add_dummy(self, costs, supplies, demands):
        total_sup = sum(supplies)
        total_dem = sum(demands)
        dummy = None
        # копируем чтобы не менять входные списки напрямую
        costs2 = [row.copy() for row in costs]
        supplies2 = supplies.copy()
        demands2 = demands.copy()
        if total_sup == total_dem:
            return costs2, supplies2, demands2, None
        if total_sup > total_dem:
            diff = total_sup - total_dem
            # добавляем фиктивного потребителя (столбец) с нулевыми затратами
            for row in costs2:
                row.append(0)
            demands2.append(diff)
            dummy = ('фиктивный потребитель', diff)
        else:
            diff = total_dem - total_sup
            # добавляем фиктивного поставщика (строку)
            costs2.append([0]*len(demands2))
            supplies2.append(diff)
            dummy = ('фиктивный поставщик', diff)
        return costs2, supplies2, demands2, dummy

    # ------------------ метод северо-западного угла ------------------
    def compute_nw_steps(self, costs, supplies, demands):
        R = len(supplies)
        C = len(demands)
        i = j = 0
        s = supplies.copy()
        d = demands.copy()
        allocations = [[None]*C for _ in range(R)]
        steps = []  # (i,j,amt, exhausted)
        while i < R and j < C:
            amt = min(s[i], d[j])
            if amt > 0:
                allocations[i][j] = amt
            else:
                allocations[i][j] = 0
            s[i] -= amt
            d[j] -= amt
            if s[i] == 0 and d[j] == 0:
                steps.append((i,j,amt,'both'))
                # по соглашению сдвигаем сначала по столбцам
                j += 1
            elif s[i] == 0:
                steps.append((i,j,amt,'sup'))
                i += 1
            else:
                steps.append((i,j,amt,'dem'))
                j += 1
        return allocations, steps

    # ------------------ показать решение без анимации ------------------
    def compute_and_show(self):
        inp = self.read_input()
        if inp is None:
            return
        costs, supplies, demands = inp
        costs2, supplies2, demands2, dummy = self.balance_check_and_add_dummy(costs, supplies, demands)

        allocations, steps = self.compute_nw_steps(costs2, supplies2, demands2)

        # если добавили фиктивного — нужно обновить интерфейс (добавить столбец/строку на холсте)
        # проще: уведомим пользователя, но не перестраиваем интерфейс; в видео часто добавляют пометку
        if dummy:
            messagebox.showinfo('Баланс', f'Система несбалансирована. Добавлен {dummy[0]} = {dummy[1]} (с нулевыми затратами).')

        # отобразим allocations в ячейках
        # если размеры интерфейса отличаются (например был добавлен фиктивный столбец), динамически расширим отображение
        self.ensure_display_size(len(allocations), len(allocations[0]))

        for i in range(len(allocations)):
            for j in range(len(allocations[0])):
                val = allocations[i][j]
                if val is None:
                    text = ''
                else:
                    text = str(val)
                self.canvas.itemconfigure(self.alloc_text[i][j], text=text)
                if val != 0 and val is not None:
                    # подсвечиваем зелёным как в видео и сохраняем этот цвет
                    self.canvas.itemconfigure(self.cell_rect[i][j], fill='lightgreen')
                    self.green_cells.add((i,j))
        # итоговая стоимость
        total = 0
        for i in range(len(allocations)):
            for j in range(len(allocations[0])):
                a = allocations[i][j]
                if a and a != 0:
                    c = costs2[i][j]
                    total += a * c
        self.total_label.config(text=f'Итоговая стоимость: {total}')
        self.status_label.config(text='Статус: опорное решение построено (без анимации)')

        # сохраним шаги для анимации, если понадобится
        self._steps = steps
        self._anim_idx = 0

    # ------------------ обеспечить корректный размер отображения (при добавлении фиктивного) ------------------
    def ensure_display_size(self, R_needed, C_needed):
        # Если интерфейсная сетка меньше, чем размеры решения (например добавили фиктивный столбец), перестроим таблицу
        R = len(self.cost_entries)
        C = len(self.cost_entries[0])
        if R == R_needed and C == C_needed:
            return
        # сохраняем текущие значения, затем создаём новую таблицу и восстанавливаем
        costs, supplies, demands = self.read_input() or ([],[],[])
        # обновим переменные размеров
        self.num_sup.set(R_needed)
        self.num_dem.set(C_needed)
        self.build_table_from_sizes()
        # восстановим старые значения по возможности
        # заполняем costs если есть
        for i in range(min(R_needed, len(costs))):
            for j in range(min(C_needed, len(costs[0]))):
                self.cost_entries[i][j].delete(0, 'end')
                self.cost_entries[i][j].insert(0, str(costs[i][j]))
        for i in range(min(R_needed, len(supplies))):
            self.sup_entries[i].delete(0, 'end')
            self.sup_entries[i].insert(0, str(supplies[i]))
        for j in range(min(C_needed, len(demands))):
            self.dem_entries[j].delete(0, 'end')
            self.dem_entries[j].insert(0, str(demands[j]))

    # ------------------ анимация ------------------
    def prepare_animation(self):
        inp = self.read_input()
        if inp is None:
            return False
        costs, supplies, demands = inp
        costs2, supplies2, demands2, dummy = self.balance_check_and_add_dummy(costs, supplies, demands)
        allocations, steps = self.compute_nw_steps(costs2, supplies2, demands2)
        if dummy:
            messagebox.showinfo('Баланс', f'Система несбалансирована. Добавлен {dummy[0]} = {dummy[1]} (с нулевыми затратами).')

        # подготовим данные для анимации
        self.ensure_display_size(len(allocations), len(allocations[0]))
        # очистим отображение allocations
        for i in range(len(self.alloc_text)):
            for j in range(len(self.alloc_text[0])):
                self.canvas.itemconfigure(self.alloc_text[i][j], text='')
        self._steps = steps
        self._allocs = allocations
        self._anim_idx = 0
        self.green_cells.clear()
        self.status_label.config(text='Статус: готово к анимации')
        return True

    def step_once(self):
        if not self._steps:
            ok = self.prepare_animation()
            if not ok:
                return
        if self._anim_idx >= len(self._steps):
            self.status_label.config(text='Статус: анимация завершена')
            return
        i,j,amt,ex = self._steps[self._anim_idx]
        rect = self.cell_rect[i][j]
        # подсветка зелёным (и сохраняем этот цвет)
        self.canvas.itemconfigure(rect, fill='lightgreen')
        self.green_cells.add((i,j))
        # плавное заполнение числа
        self.canvas.itemconfigure(self.alloc_text[i][j], text='0')
        self._show_increment(i, j, 0, amt, lambda: self._after_step(i,j,amt,ex))

    def _show_increment(self, i, j, cur, target, cb):
        if target == 0:
            self.canvas.itemconfigure(self.alloc_text[i][j], text='0')
            self.after(300, cb)
            return
        step = max(1, target // 6)
        cur += step
        if cur > target:
            cur = target
        self.canvas.itemconfigure(self.alloc_text[i][j], text=str(cur))
        if cur >= target:
            self.after(300, cb)
        else:
            self.after(120, lambda: self._show_increment(i, j, cur, target, cb))

    def _after_step(self, i, j, amt, exhausted):
        # После показа шага — отмечаем исчерпанные подписи (перечёркиваем)
        # перечеркнуть поставку/потребность в зависимости от exhausted
        if exhausted in ('sup', 'both'):
            # перечеркнуть поставку i
            # создаём красную линию поверх подписи (ищем bbox подписи — текст был создан при build_table_from_sizes)
            # при размещении Entry подписи не имеют id, поэтому просто рисуем временную линию рядом
            # найдём approximate coords
            coords = self.canvas.coords(self.cell_rect[i][0])
            if coords:
                x1,y1,x2,y2 = coords
                ymid = (y1+y2)/2
                # линия справа от таблицы
                x_start = x2 + 10
                x_end = x2 + 110
                line = self.canvas.create_line(x_start, ymid, x_end, ymid, fill='red', width=3)
        if exhausted in ('dem', 'both'):
            coords = self.canvas.coords(self.cell_rect[0][j])
            if coords:
                x1,y1,x2,y2 = coords
                xmid = (x1+x2)/2
                y_start = y1 - 60
                y_end = y1 - 8
                line = self.canvas.create_line(xmid, y_start, xmid, y_end, fill='red', width=3)

        # обновляем индекс и, если авто, запускаем следующий шаг
        self._anim_idx += 1
        if self._auto_play:
            self.after(500, self.step_once)
        else:
            # если достигли конца — показываем итоговую стоимость
            if self._anim_idx >= len(self._steps):
                self.show_total_after_animation()

    def toggle_auto(self):
        if not self._steps:
            ok = self.prepare_animation()
            if not ok:
                return
        self._auto_play = not self._auto_play
        if self._auto_play:
            self.step_once()
        else:
            # остановка
            self.status_label.config(text='Статус: авто-демонстрация остановлена')

    def show_total_after_animation(self):
        # вычисляем итоговую стоимость по текущим отображённым allocations и введённым costs
        inp = self.read_input()
        if inp is None:
            return
        costs, supplies, demands = inp
        # если при анимации была добавлена фиктивная строка/столбец — учтём это, используя размеры _allocs
        allocations = getattr(self, '_allocs', None)
        if allocations is None:
            return
        # если размер allocations больше чем costs — дополним costs нулями
        R = len(allocations)
        C = len(allocations[0])
        costs2 = [row.copy() for row in costs]
        if len(costs2) < R:
            for _ in range(R - len(costs2)):
                costs2.append([0]*C)
        for row in costs2:
            if len(row) < C:
                row.extend([0]*(C - len(row)))
        total = 0
        for i in range(R):
            for j in range(C):
                a = allocations[i][j]
                if a and a != 0:
                    total += a * costs2[i][j]
        self.total_label.config(text=f'Итоговая стоимость: {total}')
        self.status_label.config(text='Статус: анимация завершена, показан итог')

    # ------------------ очистка ------------------
    def clear_allocations(self):
        # убираем числа в правых углах и снимаем зелёную заливку (по желанию оставляем зелёные? сохраняем как в видео — сохраняем зелёные)
        # пользователь просил, чтобы зелёный цвет сохранялся — поэтому удаляем только числа, но цвет оставляем
        for i in range(len(self.alloc_text)):
            for j in range(len(self.alloc_text[0])):
                self.canvas.itemconfigure(self.alloc_text[i][j], text='')
        # снимаем перечёркивания
        for item in self.canvas.find_all():
            # удалим только линии цвета red, чтобы убрать перечёркивания
            try:
                if self.canvas.type(item) == 'line':
                    color = self.canvas.itemcget(item, 'fill')
                    if color == 'red':
                        self.canvas.delete(item)
            except Exception:
                pass
        self.status_label.config(text='Статус: выделения очищены (цвета сохранены)')
        self.total_label.config(text='Итоговая стоимость: —')


if __name__ == '__main__':
    app = NWCornerApp()
    app.mainloop()