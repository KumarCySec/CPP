import flet as ft

class CrudView(ft.Container):
    def __init__(self, db_manager, model_class, columns, explicit_fields=None, relation_map=None, labels=None):
        super().__init__()
        self.db_manager = db_manager
        self.model = model_class
        self.columns = columns # List of (Header, Attr)
        self.fields = explicit_fields if explicit_fields else [c[1] for c in columns]
        self.relation_map = relation_map if relation_map else {}
        self.labels = labels if labels else {}
        self.expand = True
        self.padding = 10
        self.all_records = []
        
        self.selected_id = None
        
        self.setup_ui()
        self.setup_ui()
        # self.load_data() # Moved to did_mount

    def did_mount(self):
        self.load_data()

    def setup_ui(self):
        # Toolbar
        self.search_field = ft.TextField(hint_text="Search...", width=200, height=40, content_padding=10)
        self.search_field.on_change = self.on_search
        
        self.btn_add = ft.ElevatedButton("Add New", icon="add", on_click=self.open_add_dialog)
        self.btn_edit = ft.ElevatedButton("Edit", icon="edit", on_click=self.open_edit_dialog, disabled=True)
        self.btn_del = ft.ElevatedButton("Delete", icon="delete", on_click=self.delete_record, disabled=True, color="red")
        
        toolbar = ft.Row([self.search_field, self.btn_add, self.btn_edit, self.btn_del])
        
        # Table
        self.table = ft.DataTable(
            columns=[ft.DataColumn(ft.Text(c[0])) for c in self.columns],
            rows=[],
            border=ft.border.all(1, "grey300"),
            vertical_lines=ft.border.BorderSide(1, "grey200"),
            heading_row_color="grey100",
            show_checkbox_column=False,
        )
        # Flet DataTable checkbox logic is slightly different, on_select_changed on row?
        # We need to track selection manually if we want single selection behavior easily?
        # Or loop through rows.
        
        self.content = ft.Column([toolbar, ft.Row([self.table], scroll=ft.ScrollMode.AUTO, expand=True)], expand=True)

    def load_data(self):
        session = self.db_manager.get_session()
        try:
            self.all_records = session.query(self.model).all()
            self._render_table(self.all_records)
        finally:
            session.close()

    def _render_table(self, records):
        self.table.rows = []
        for rec in records:
            cells = []
            for _, attr in self.columns:
                val = str(getattr(rec, attr, ""))
                # Wrap in Container for click detection
                cells.append(ft.DataCell(
                    ft.Container(
                        content=ft.Text(val),
                        on_click=lambda e, r=rec: self.on_row_select(e, r),
                        padding=5,
                        expand=True
                    )
                ))
            
            row = ft.DataRow(
                cells=cells,
                selected=False # Managed via state if needed
            )
            # Store ID in data? Flet DataRow doesn't have data prop. 
            # We captured 'r=rec' in lambda.
            self.table.rows.append(row)
        
        if self.table.page:
            self.table.update()

    def on_row_select(self, e, record):
        # Single selection logic
        selected = e.control.selected
        # Unselect all others
        for row in self.table.rows:
            row.selected = False
        
        e.control.selected = selected
        self.selected_id = record.id if selected else None
        
        # Enable buttons
        self.btn_edit.disabled = not selected
        self.btn_del.disabled = not selected
        self.btn_edit.update()
        self.btn_del.update()
        self.table.update()

    def on_search(self, e):
        term = e.control.value.lower()
        filtered = []
        for rec in self.all_records:
            match = False
            for _, attr in self.columns:
                if term in str(getattr(rec, attr, "")).lower():
                    match = True
                    break
            if match:
                filtered.append(rec)
        self._render_table(filtered)

    def open_add_dialog(self, e):
        self._open_form_dialog("Add Record")

    def open_edit_dialog(self, e):
        if not self.selected_id: return
        session = self.db_manager.get_session()
        rec = session.get(self.model, self.selected_id)
        session.close()
        if rec:
            initial_data = {f: getattr(rec, f) for f in self.fields}
            self._open_form_dialog("Edit Record", initial_data, self.selected_id)

    def delete_record(self, e):
        if not self.selected_id: return
        
        def confirm_del(e):
            session = self.db_manager.get_session()
            try:
                rec = session.get(self.model, self.selected_id)
                if rec:
                    session.delete(rec)
                    session.commit()
                self.selected_id = None
                self.btn_edit.disabled = True
                self.btn_del.disabled = True
                self.btn_edit.update()
                self.btn_del.update()
                self.load_data()
                self.page.dialog.open = False
                self.page.update()
            except Exception as ex:
                print(ex)
                session.rollback()
            finally:
                session.close()

        dlg = ft.AlertDialog(
            title=ft.Text("Confirm Delete"),
            content=ft.Text("Are you sure?"),
            actions=[
                ft.TextButton("Yes", on_click=confirm_del),
                ft.TextButton("No", on_click=lambda _: self._close_dialog()),
            ]
        )
        self.page.dialog = dlg
        dlg.open = True
        self.page.update()

    def _open_form_dialog(self, title, initial_data=None, rec_id=None):
        form_fields = {}
        
        content = ft.Column(scroll=ft.ScrollMode.AUTO)
        
        for field in self.fields:
            label = self.labels.get(field, field.replace("_", " ").title())
            val = initial_data.get(field, "") if initial_data else ""
            
            if field in self.relation_map:
                # Dropdown
                combo = ft.Dropdown(label=label, value=str(val) if val else None, options=[])
                # Populate
                model, disp_attr = self.relation_map[field][:2]
                val_attr = self.relation_map[field][2] if len(self.relation_map[field]) > 2 else "id"
                
                session = self.db_manager.get_session()
                objs = session.query(model).all()
                combo.options = [ft.dropdown.Option(str(getattr(o, val_attr)), str(getattr(o, disp_attr))) for o in objs]
                session.close()
                
                content.controls.append(combo)
                form_fields[field] = combo
            else:
                txt = ft.TextField(label=label, value=str(val))
                content.controls.append(txt)
                form_fields[field] = txt

        def save(e):
            data = {}
            for f, ctrl in form_fields.items():
                if isinstance(ctrl, ft.Dropdown):
                    data[f] = ctrl.value
                else:
                    data[f] = ctrl.value
            
            # Type Conversion (Simple heuristic)
            for k, v in data.items():
                if k.endswith("id") and v:
                     try: data[k] = int(v)
                     except: pass
                elif k in ['utl', 'ltl', 'drawing_ref_val', 'drawing_val', 'offset']:
                     try: data[k] = float(v)
                     except: pass
            
            session = self.db_manager.get_session()
            try:
                if rec_id:
                    # Update
                    rec = session.get(self.model, rec_id)
                    for k, val in data.items():
                        if val is not None: setattr(rec, k, val)
                else:
                    # Add
                    obj = self.model(**data)
                    session.add(obj)
                session.commit()
                self._close_dialog()
                self.load_data()
            except Exception as ex:
                print(f"Save Error: {ex}")
                session.rollback()
            finally:
                session.close()

        dlg = ft.AlertDialog(
            title=ft.Text(title),
            content=ft.Container(content, width=400, height=500),
            actions=[
                ft.TextButton("Save", on_click=save),
                ft.TextButton("Cancel", on_click=lambda _: self._close_dialog()),
            ]
        )
        self.page.dialog = dlg
        dlg.open = True
        self.page.update()

    def _close_dialog(self):
        if self.page.dialog:
            self.page.dialog.open = False
            self.page.update()

