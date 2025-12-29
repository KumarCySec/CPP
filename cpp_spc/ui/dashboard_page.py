from PySide6.QtWidgets import (QWidget, QVBoxLayout, QTableView, QHeaderView, 
                               QLabel, QHBoxLayout, QLineEdit, QComboBox)
from PySide6.QtCore import Qt, QAbstractTableModel, Slot, QTimer, QSortFilterProxyModel, QModelIndex
from PySide6.QtGui import QColor
from collections import deque
from ..config import COLOR_ACCEPT, COLOR_REJECT, COLOR_REWORK
from ..database.db_manager import DatabaseManager
from ..database.models import PartConfig, Part, Customer, Employee, Machine

class EnrichedPacket:
    def __init__(self, packet, item_name="-", customer_name="-", 
                 operator_name="-", machine_name="-"):
        self.packet = packet
        self.item_name = item_name
        self.customer_name = customer_name
        self.operator_name = operator_name
        self.machine_name = machine_name

class PacketTableModel(QAbstractTableModel):
    def __init__(self, data_list=None):
        super().__init__()
        self._data = data_list if data_list is not None else []
        # Organized Structure: Date, Time, Reading, Offset, Status, Gauge, CH, Drawing, Emp, Comp, Item, Machine, Customer
        self._headers = [
            "Date", "Time", 
            "Reading", "Offset", "Status",
            "Air Gauge ID", "Channel", 
            "Drawing", 
            "Operator", "Comp ID", "Item", 
            "Machine", "Customer"
        ]

    def rowCount(self, parent=None):
        return len(self._data)

    def columnCount(self, parent=None):
        return len(self._headers)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        
        row_idx = len(self._data) - 1 - index.row()
        item = self._data[row_idx]
        pkt = item.packet
        
        if role == Qt.DisplayRole:
            col = index.column()
            if col == 0: return pkt.timestamp.strftime("%Y-%m-%d")
            elif col == 1: return pkt.timestamp.strftime("%H:%M:%S")
            elif col == 2: return f"{pkt.measured_val:.4f}"
            elif col == 3: return str(pkt.offset)
            elif col == 4: return pkt.status
            elif col == 5: return str(pkt.air_gauge_id)
            elif col == 6: return str(pkt.channel_no)
            elif col == 7: return f"{pkt.drawing_val:.4f}"
            elif col == 8: return f"{pkt.operator_id} - {item.operator_name}"
            elif col == 9: return str(pkt.component_id)
            elif col == 10: return item.item_name
            elif col == 11: return f"{pkt.machine_id} - {item.machine_name}"
            elif col == 12: return item.customer_name
                
        if role == Qt.BackgroundRole:
            if pkt.status == "ACCEPTED": return QColor(COLOR_ACCEPT)
            elif pkt.status == "REJECTED": return QColor(COLOR_REJECT)
            elif pkt.status == "REWORK": return QColor(COLOR_REWORK)

        return None

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return self._headers[section]
        return None

    def add_packets(self, new_items):
        if not new_items: return
        self.beginInsertRows(QModelIndex(), 0, len(new_items) - 1)
        self._data.extend(new_items)
        if len(self._data) > 2000:
             self._data = self._data[-2000:]
        self.endInsertRows()

class DashboardPage(QWidget):
    def __init__(self):
        super().__init__()
        self.layout = QVBoxLayout(self)
        self.db = DatabaseManager()
        
        # Caches
        self.part_cache = {}    # (gauge_id, ch) -> (item_name, cust_name)
        self.op_cache = {}      # operator_id -> name
        self.machine_cache = {} # machine_code -> name
        
        # --- Top Bar ---
        top_bar = QHBoxLayout()
        
        self.title = QLabel("Live Data Feed")
        self.title.setStyleSheet("font-size: 18px; font-weight: bold;")
        top_bar.addWidget(self.title)
        
        top_bar.addStretch()
        
        # Search
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search All Columns...")
        self.search_input.textChanged.connect(self.apply_filter)
        top_bar.addWidget(self.search_input)
        
        # Filter Status
        self.status_filter = QComboBox()
        self.status_filter.addItems(["ALL STATUS", "ACCEPTED", "REJECTED", "REWORK"])
        self.status_filter.currentTextChanged.connect(self.apply_filter)
        top_bar.addWidget(self.status_filter)
        
        self.layout.addLayout(top_bar)
        
        # --- Table ---
        self.table_view = QTableView()
        self.model = PacketTableModel()
        
        self.proxy_model = QSortFilterProxyModel()
        self.proxy_model.setSourceModel(self.model)
        self.proxy_model.setFilterKeyColumn(-1) 
        self.proxy_model.setFilterCaseSensitivity(Qt.CaseInsensitive)
        
        self.table_view.setModel(self.proxy_model)
        self.table_view.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table_view.setAlternatingRowColors(True)
        
        self.layout.addWidget(self.table_view)
        
        # Logic
        self.refresh_cache()
        
        self.packet_buffer = []
        self.update_timer = QTimer()
        self.update_timer.setInterval(100) # 100ms for Realtime feel
        self.update_timer.timeout.connect(self.flush_buffer)
        self.update_timer.start()

    def refresh_cache(self):
        """Loads all master data constraints for Lookup"""
        session = self.db.get_session()
        try:
            # 1. Part Configs
            configs = session.query(PartConfig).all()
            self.part_cache = {}
            for c in configs:
                key = (c.air_gauge_id, c.channel_no)
                p = c.part
                cust_name = p.customer.name if (p and p.customer) else "-"
                item_name = p.full_name if p else "-"
                self.part_cache[key] = (item_name, cust_name)
            
            # 2. Employees
            emps = session.query(Employee).all()
            self.op_cache = {e.operator_id: e.name for e in emps if e.operator_id}
            
            # 3. Machines
            machs = session.query(Machine).all()
            self.machine_cache = {m.machine_code: m.name for m in machs if m.machine_code}
            
        except Exception as e:
            print(f"Cache Load Error: {e}")
        finally:
            session.close()

    @Slot(object)
    def update_data(self, packet):
        # 1. Part Lookup
        key = (packet.air_gauge_id, packet.channel_no)
        part_info = self.part_cache.get(key, ("Unknown Item", "Unknown Cust"))
        
        # 2. Operator Lookup
        op_name = self.op_cache.get(packet.operator_id, "Unknown")
        
        # 3. Machine Lookup 
        # packet.machine_id is int, db is string? Assumed mapping.
        mach_key = str(packet.machine_id).zfill(2) # "1" -> "01"
        mach_name = self.machine_cache.get(mach_key, self.machine_cache.get(str(packet.machine_id), "Unknown"))
        
        enriched = EnrichedPacket(
            packet, 
            item_name=part_info[0], 
            customer_name=part_info[1],
            operator_name=op_name,
            machine_name=mach_name
        )
        self.packet_buffer.append(enriched)

    def flush_buffer(self):
        if self.packet_buffer:
            self.model.add_packets(self.packet_buffer)
            self.packet_buffer = []

    def apply_filter(self):
        stat = self.status_filter.currentText()
        search = self.search_input.text()
        
        if stat != "ALL STATUS":
            # Status is Col 4 now
            self.proxy_model.setFilterKeyColumn(4) 
            self.proxy_model.setFilterFixedString(stat)
        else:
            self.proxy_model.setFilterKeyColumn(-1)
            self.proxy_model.setFilterFixedString(search)
