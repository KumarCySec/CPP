from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget, 
                               QTableWidgetItem, QDialog, QFormLayout, QLineEdit, QLabel, 
                               QHeaderView, QMessageBox, QAbstractItemView, QComboBox)
from PySide6.QtCore import Qt, Signal
import datetime

class GenericCrudWidget(QWidget):
    """Generic CRUD Widget for SQLAlchemy models."""
    def __init__(self, db_manager, model_class, columns, explicit_fields=None, relation_map=None, labels=None, unique_keys=None):
        super().__init__()
        self.db = db_manager
        self.model = model_class
        self.columns = columns
        self.fields = explicit_fields if explicit_fields else [c[1] for c in self.columns]
        self.relation_map = relation_map if relation_map else {}
        self.labels = labels if labels else {} # Custom labels for form fields
        self.unique_keys = unique_keys if unique_keys else [] # Fields that must be unique in combination
        
        self.all_records = [] # Cache for filtering
        
        self.init_ui()
        self.load_data()
        
    def init_ui(self):
        self.layout = QVBoxLayout(self)
        
        # Tools Layout
        self.tools_layout = QHBoxLayout()
        
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search...")
        self.search_input.textChanged.connect(self.filter_data)
        self.tools_layout.addWidget(self.search_input)
        
        self.btn_add = QPushButton("Add New")
        self.btn_add.clicked.connect(self.open_add_dialog)
        self.tools_layout.addWidget(self.btn_add)
        
        self.btn_edit = QPushButton("Edit Selected")
        self.btn_edit.clicked.connect(self.open_edit_dialog)
        self.tools_layout.addWidget(self.btn_edit)

        self.btn_del = QPushButton("Delete Selected")
        self.btn_del.clicked.connect(self.delete_record)
        self.tools_layout.addWidget(self.btn_del)
        
        self.btn_refresh = QPushButton("Refresh")
        self.btn_refresh.clicked.connect(self.load_data)
        self.tools_layout.addWidget(self.btn_refresh)
        
        self.layout.addLayout(self.tools_layout)
        
        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(len(self.columns))
        self.table.setHorizontalHeaderLabels([c[0] for c in self.columns])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers) # Read only
        self.layout.addWidget(self.table)

    def load_data(self):
        session = self.db.get_session()
        try:
            self.all_records = session.query(self.model).all()
            self.filter_data()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load data: {e}")
        finally:
            session.close()

    def filter_data(self):
        query = self.search_input.text().lower()
        self.table.setRowCount(0)
        
        filtered = []
        for rec in self.all_records:
            match = False
            for _, attr in self.columns:
                val = getattr(rec, attr, "")
                # Resolve Relation Display
                if attr in self.relation_map:
                     # This handling is tricky without "loading" the relation.
                     # But for now, we rely on the attr being the foreign key ID.
                     # Using "item_display" property approach is cleaner for the Table.
                     pass 
                
                val_str = str(val).lower()
                if query in val_str:
                    match = True
                    break
            if match:
                filtered.append(rec)
        
        for row_idx, rec in enumerate(filtered):
            self.table.insertRow(row_idx)
            # First item with ID
            attr0 = self.columns[0][1]
            val0 = getattr(rec, attr0, "")
            item0 = QTableWidgetItem(str(val0))
            item0.setData(Qt.UserRole, rec.id) 
            self.table.setItem(row_idx, 0, item0)
            
            for col_idx, (_, attr) in enumerate(self.columns):
                if col_idx == 0: continue
                val = getattr(rec, attr, "")
                self.table.setItem(row_idx, col_idx, QTableWidgetItem(str(val)))

    def open_add_dialog(self):
        dlg = RecordDialog(self, title="Add Record", fields=self.fields, 
                           relation_map=self.relation_map, db=self.db, labels=self.labels)
        if dlg.exec():
            data = dlg.get_data()
            self.save_record(data)


    def open_edit_dialog(self):
        sel = self.table.selectedItems()
        if not sel:
            return
        
        rec_id = self.table.item(sel[0].row(), 0).data(Qt.UserRole)
        session = self.db.get_session()
        rec = session.get(self.model, rec_id)
        
        if rec:
            # Prepare initial data
            init_data = {f: getattr(rec, f) for f in self.fields}
            dlg = RecordDialog(self, title="Edit Record", fields=self.fields, 
                               relation_map=self.relation_map, db=self.db, 
                               initial_data=init_data, labels=self.labels)
            if dlg.exec():
                new_data = dlg.get_data()
                self.update_record(rec_id, new_data)
        session.close()

    def save_record(self, data):
        session = self.db.get_session()
        try:
            # Unique Constraint Check
            if self.unique_keys:
                filters = {k: data[k] for k in self.unique_keys if k in data}
                if len(filters) == len(self.unique_keys):
                    existing = session.query(self.model).filter_by(**filters).first()
                    if existing:
                        QMessageBox.warning(self, "Validation Error", 
                                            f"A record with this combination already exists.")
                        return

            obj = self.model(**data)
            session.add(obj)
            session.commit()
            self.load_data()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Save failed: {e}")
        finally:
            session.close()

    def update_record(self, rec_id, data):
        session = self.db.get_session()
        try:
            rec = session.get(self.model, rec_id)
            if rec:
                for k, v in data.items():
                    setattr(rec, k, v)
                session.commit()
                self.load_data()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Update failed: {e}")
        finally:
            session.close()

    def delete_record(self):
        sel = self.table.selectedItems()
        if not sel:
            return
            
        rec_id = self.table.item(sel[0].row(), 0).data(Qt.UserRole)
        
        reply = QMessageBox.question(self, 'Confirm Delete', 
                                     "Are you sure you want to delete this record?", 
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        
        if reply == QMessageBox.Yes:
            session = self.db.get_session()
            try:
                rec = session.get(self.model, rec_id)
                if rec:
                    session.delete(rec)
                    session.commit()
                    self.load_data()
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Delete failed: {e}")
            finally:
                session.close()

class RecordDialog(QDialog):
    def __init__(self, parent, title, fields, relation_map, db, initial_data=None, labels=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.fields = fields
        self.relation_map = relation_map
        self.db = db
        self.initial_data = initial_data or {}
        self.labels = labels or {}
        
        self.inputs = {}
        self.init_ui()

    def init_ui(self):
        layout = QFormLayout(self)
        
        for field in self.fields:
            # Determine Label
            if field in self.labels:
                label_text = self.labels[field]
            else:
                label_text = field.replace("_", " ").title()
            
            if field in self.relation_map:
                # ComboBox for FK
                # Handle 2 or 3 element tuple
                rel_info = self.relation_map[field]
                if len(rel_info) == 2:
                    model, disp_attr = rel_info
                    val_attr = "id"
                else:
                    model, disp_attr, val_attr = rel_info
                
                cb = QComboBox()
                self._populate_combo(cb, model, disp_attr, val_attr)
                
                # Set initial value
                if field in self.initial_data:
                    current_val = self.initial_data[field]
                    # Find index
                    # Stored user data in combo
                    for i in range(cb.count()):
                        if cb.itemData(i) == current_val:
                            cb.setCurrentIndex(i)
                            break
                
                self.inputs[field] = cb
                layout.addRow(label_text, cb)
                
            else:
                # Text Input
                inp = QLineEdit()
                if field in self.initial_data:
                    inp.setText(str(self.initial_data[field]))
                self.inputs[field] = inp
                layout.addRow(label_text, inp)

        
        btn_box = QHBoxLayout()
        btn_ok = QPushButton("Save")
        btn_ok.clicked.connect(self.validate_and_accept)
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        
        btn_box.addWidget(btn_ok)
        btn_box.addWidget(btn_cancel)
        layout.addRow(btn_box)

    def validate_and_accept(self):
        # Mandatory Field Check
        for field, widget in self.inputs.items():
            if isinstance(widget, QComboBox):
                if widget.currentData() is None:
                    QMessageBox.warning(self, "Validation Error", f"Field '{field}' is required.")
                    return
            else:
                if not widget.text().strip():
                    QMessageBox.warning(self, "Validation Error", f"Field '{field}' is required.")
                    return
        self.accept()


    def _populate_combo(self, cb, model, disp_attr, val_attr="id"):
        session = self.db.get_session()
        try:
            objs = session.query(model).all()
            for o in objs:
                text = str(getattr(o, disp_attr, "Unknown"))
                val = getattr(o, val_attr)
                cb.addItem(text, val) # Store configured value as user data
        finally:
            session.close()

    def get_data(self):
        data = {}
        for field, widget in self.inputs.items():
            if isinstance(widget, QComboBox):
                data[field] = widget.currentData() # Get stored value
            else:
                val = widget.text()
                # Basic Type Handling
                if field in ['utl', 'ltl', 'drawing_ref_val', 'drawing_val', 'offset']:
                    try:
                        data[field] = float(val) if val else 0.0
                    except:
                        data[field] = 0.0
                elif field in ['air_gauge_id', 'channel_no', 'part_id']: # IDs are ints
                     # Note: part_id logic handled by Combo usually, but if manual?
                    try:
                        data[field] = int(val) if val else 0
                    except:
                        data[field] = 0
                else:
                    data[field] = val
        return data
