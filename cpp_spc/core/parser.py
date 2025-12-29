from datetime import datetime

class Packet:
    def __init__(self, raw_data, timestamp, air_gauge_id, channel_no, drawing_val, 
                 measured_val, status, operator_id, component_id, machine_id, offset):
        self.raw_data = raw_data
        self.timestamp = timestamp
        self.air_gauge_id = air_gauge_id
        self.channel_no = channel_no
        self.drawing_val = drawing_val
        self.measured_val = measured_val
        self.status = status
        self.operator_id = operator_id
        self.component_id = component_id
        self.machine_id = machine_id
        self.offset = offset

    def __repr__(self):
        return f"<Packet AG:{self.air_gauge_id} CH:{self.channel_no} Val:{self.measured_val} ST:{self.status}>"

def parse_packet(packet_str: str) -> Packet | None:
    """
    Parses a 55-character string based on the strict bit split standard.
    
    Structure:
    1-2: Hour
    3-4: Minute
    5-6: Second
    8-13: Date (DDMMYY)
    14-16: Air Gauge ID (3 digits)
    17-18: Channel No
    19-20: Offset Value
    22-28: Drawing Value (XXX.XXXX)
    31-37: Measured Reading (XXX.XXXX)
    38: Status (A/B/C)
    39-48: Component ID
    49-51: Operator ID
    52-53: CNC / Machine ID
    """
    try:
        # 1. Basic Validation
        if not packet_str:
            return None
        
        # Strip potential CRLF just to check length, but the indices are absolute 
        # based on the start. Ideally, we expect exactly 55 chars.
        # However, serial reading might give us *.....#\r\n. 
        # The prompt says "Fixed total length = 55 characters". 
        # If it starts with * and ends with #, it might be 55 exactly.
        
        # Let's clean whitespace for safety, but check the core content.
        clean_pkt = packet_str.strip()
        
        if not clean_pkt.startswith("*") or not clean_pkt.endswith("#"):
            return None
        
        # Check explicit length if strictness is required.
        # "Fixed total length = 55 characters" - likely content length or content + delimiters.
        # Assuming the indices provided (up to 53 for CNC + start/end char)
        # Let's respect indices. Index 53 is 54th char. # is probably at 54 (0-indexed).
        # Let's rely on indices from the spec.
        
        # Python 0-indexed Mapping:
        # Bit 1 = Index 1 (since 0 is '*') (Assuming 1-based indexing in spec usually means 1st char after start?)
        # WAIT. Let's look at the reference file code provided in Step 5:
        # data[1:3] -> Hour.  (Chars 1,2) -> 0 is Start '*'. CORRECT.
        # data[52:54] -> CNC. 
        # data[54] -> '#' ? Or is it length 55 implying 0..54?
        
        if len(clean_pkt) < 55: 
            return None

        # 2. Extract Fields (Using ranges from Spec/Code)
        data = clean_pkt

        # Time
        hh = data[1:3]
        mm = data[3:5]
        ss = data[5:7]
        
        # Date
        ddmmyy = data[8:14] # 8,9,10,11,12,13
        
        # Parse datetime
        # Format: DDMMYY HHMMSS
        dt_str = f"{ddmmyy}{hh}{mm}{ss}"
        try:
            timestamp = datetime.strptime(dt_str, "%d%m%y%H%M%S")
        except ValueError:
            timestamp = datetime.now() # Fallback

        # Air Gauge ID (14-16) -> 14,15,16
        ag_raw = data[14:17]
        try:
            airgauge_id = int(ag_raw) % 1000 # As per Ref: "Always treat AirGauge ID as last 3 digits"
        except ValueError:
            airgauge_id = 0

        # Channel (17-18) -> 17,18
        try:
            channel_no = int(data[17:19])
        except ValueError:
            channel_no = 0

        # Offset (19-20) -> 19,20
        try:
            offset_val = int(data[19:21])
        except ValueError:
            offset_val = 0

        # Drawing Value (22-28) -> 7 chars. Spec says XXX.XXXX, but input is likely XXXXXXX
        # Code Ref: draw = data[22:29]
        draw_raw = data[22:29]
        drawing_val = _parse_decimal_7(draw_raw)

        # Measured Reading (31-37) -> 31..37? Code Ref: data[31:38]
        # Spec says 31-37 (7 chars). The slice [31:38] is 7 chars. Correct.
        meas_raw = data[31:38]
        measured_val = _parse_decimal_7(meas_raw)

        # Status (38)
        stat_char = data[38].upper()
        if stat_char == 'A':
            status = 'ACCEPTED'
        elif stat_char == 'B':
            status = 'REJECTED'
        elif stat_char == 'C':
            status = 'REWORK'
        else:
            status = 'UNKNOWN'

        # Component ID (39-48) -> 39..48? Code Ref: data[39:49]
        # Length 10.
        component_id = data[39:49].strip()

        # Operator ID (49-51) -> 49..51? Code Ref: data[49:52]
        operator_id = data[49:52].strip()

        # Machine ID (52-53) -> 52..53? Code Ref: data[52:54]
        try:
            machine_id = int(data[52:54])
        except ValueError:
            machine_id = 0

        return Packet(
            raw_data=clean_pkt,
            timestamp=timestamp,
            air_gauge_id=airgauge_id,
            channel_no=channel_no,
            drawing_val=drawing_val,
            measured_val=measured_val,
            status=status,
            operator_id=operator_id,
            component_id=component_id,
            machine_id=machine_id,
            offset=offset_val
        )

    except Exception as e:
        # Log error in production
        print(f"Parser Error: {e}")
        return None

def _parse_decimal_7(raw_str: str) -> float:
    """
    Parses a 7-digit string into float XXX.XXXX
    Handles non-digit cleaning if necessary.
    """
    # Remove non-digits just in case, though usually it's pre-formatted
    digits = "".join(filter(str.isdigit, raw_str))
    # Pad to ensure length if short (though unlikely in fixed packet)
    digits = digits.ljust(7, '0') 
    
    # Format: First 3 integer, Last 4 decimal
    if len(digits) >= 7:
        int_part = digits[:3]
        dec_part = digits[3:7]
        return float(f"{int_part}.{dec_part}")
    return 0.0
