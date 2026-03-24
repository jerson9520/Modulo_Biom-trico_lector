import os
import json
import xml.etree.ElementTree as ET

from xml.dom import minidom
from datetime import datetime


class FileService:
    def __init__(self, base_dir="data"):
        self.base_dir = base_dir
        os.makedirs(self.base_dir, exist_ok=True)

        self.config_path = os.path.join(base_dir, "config.xml")
        self.state_path = os.path.join(base_dir, "state.xml")
        self.pending_path = os.path.join(base_dir, "pending_marks.xml")
        self.output_json_path = os.path.join(base_dir, "marcaciones_hoy.json")
        self.output_xml_path = os.path.join(base_dir, "marcaciones_hoy.xml")

    def now_local(self):
        return datetime.now().astimezone()

    def prettify_xml(self, element):
        rough_string = ET.tostring(element, encoding="utf-8")
        reparsed = minidom.parseString(rough_string)
        return reparsed.toprettyxml(indent="    ", encoding="utf-8")

    def safe_int(self, value, default=0):
        try:
            return int(value)
        except Exception:
            return default

    def dict_to_mark_element(self, parent, item):
        mark = ET.SubElement(parent, "mark")

        ET.SubElement(mark, "unique_id").text = str(item.get("unique_id", ""))
        ET.SubElement(mark, "serial_no").text = str(item.get("serial_no", ""))
        ET.SubElement(mark, "employee_no").text = str(item.get("employee_no", ""))
        ET.SubElement(mark, "name").text = str(item.get("name", ""))
        ET.SubElement(mark, "time").text = str(item.get("time", ""))
        ET.SubElement(mark, "attendance_status").text = str(item.get("attendance_status", ""))
        ET.SubElement(mark, "label").text = str(item.get("label", ""))
        ET.SubElement(mark, "verify_mode").text = str(item.get("verify_mode", ""))
        ET.SubElement(mark, "door_no").text = str(item.get("door_no", ""))
        ET.SubElement(mark, "card_reader_no").text = str(item.get("card_reader_no", ""))
        ET.SubElement(mark, "major").text = str(item.get("major", ""))
        ET.SubElement(mark, "minor").text = str(item.get("minor", ""))

    # =========================================================
    # CONFIG
    # =========================================================
    def load_config(self):
        if not os.path.exists(self.config_path):
            return {
                "base_url": "",
                "username": "",
                "password": "",
                "employee_no": "",
                "max_results": "30",
                "xml_mode": "valid_today",
                "cloud_enabled": "false",
                "destination_url": "",
                "content_type": "application/xml",
                "request_timeout": "30",
            }

        tree = ET.parse(self.config_path)
        root = tree.getroot()

        return {
            "base_url": root.findtext("device/base_url", "").strip(),
            "username": root.findtext("device/username", "").strip(),
            "password": root.findtext("device/password", "").strip(),
            "employee_no": root.findtext("filters/employee_no", "").strip(),
            "max_results": root.findtext("filters/max_results", "30").strip(),
            "xml_mode": root.findtext("output/xml_mode", "valid_today").strip(),
            "cloud_enabled": root.findtext("cloud/enabled", "false").strip(),
            "destination_url": root.findtext("cloud/destination_url", "").strip(),
            "content_type": root.findtext("cloud/content_type", "application/xml").strip(),
            "request_timeout": root.findtext("general/request_timeout", "30").strip(),
        }

    def save_config(self, config_data):
        root = ET.Element("config")

        general = ET.SubElement(root, "general")
        ET.SubElement(general, "request_timeout").text = str(config_data.get("request_timeout", "30"))

        device = ET.SubElement(root, "device")
        ET.SubElement(device, "base_url").text = str(config_data.get("base_url", ""))
        ET.SubElement(device, "username").text = str(config_data.get("username", ""))
        ET.SubElement(device, "password").text = str(config_data.get("password", ""))

        filters = ET.SubElement(root, "filters")
        ET.SubElement(filters, "employee_no").text = str(config_data.get("employee_no", ""))
        ET.SubElement(filters, "max_results").text = str(config_data.get("max_results", "30"))

        output = ET.SubElement(root, "output")
        ET.SubElement(output, "xml_mode").text = str(config_data.get("xml_mode", "valid_today"))

        cloud = ET.SubElement(root, "cloud")
        ET.SubElement(cloud, "enabled").text = str(config_data.get("cloud_enabled", "false")).lower()
        ET.SubElement(cloud, "destination_url").text = str(config_data.get("destination_url", ""))
        ET.SubElement(cloud, "content_type").text = str(config_data.get("content_type", "application/xml"))

        with open(self.config_path, "wb") as f:
            f.write(self.prettify_xml(root))

    # =========================================================
    # STATE
    # =========================================================
    def ensure_state_file(self):
        if os.path.exists(self.state_path):
            return

        root = ET.Element("sync_state")
        ET.SubElement(root, "last_sync").text = ""
        ET.SubElement(root, "last_serial_no").text = "0"
        ET.SubElement(root, "last_status").text = ""
        ET.SubElement(root, "last_message").text = ""

        with open(self.state_path, "wb") as f:
            f.write(self.prettify_xml(root))

    def load_state(self):
        self.ensure_state_file()

        try:
            tree = ET.parse(self.state_path)
            root = tree.getroot()
        except ET.ParseError:
            if os.path.exists(self.state_path):
                os.remove(self.state_path)
            self.ensure_state_file()
            tree = ET.parse(self.state_path)
            root = tree.getroot()

        return {
            "last_sync": root.findtext("last_sync", "").strip(),
            "last_serial_no": self.safe_int(root.findtext("last_serial_no", "0")),
            "last_status": root.findtext("last_status", "").strip(),
            "last_message": root.findtext("last_message", "").strip(),
        }

    def save_state(self, last_serial_no, status, message):
        root = ET.Element("sync_state")
        ET.SubElement(root, "last_sync").text = self.now_local().isoformat()
        ET.SubElement(root, "last_serial_no").text = str(last_serial_no)
        ET.SubElement(root, "last_status").text = str(status)
        ET.SubElement(root, "last_message").text = str(message)

        with open(self.state_path, "wb") as f:
            f.write(self.prettify_xml(root))

    # =========================================================
    # PENDING
    # =========================================================
    def ensure_pending_file(self):
        if os.path.exists(self.pending_path):
            return

        root = ET.Element("pending_marks")
        root.set("count", "0")
        root.set("generated_at", self.now_local().isoformat())

        with open(self.pending_path, "wb") as f:
            f.write(self.prettify_xml(root))

    def load_pending_marks(self):
        self.ensure_pending_file()

        try:
            tree = ET.parse(self.pending_path)
            root = tree.getroot()
        except ET.ParseError:
            if os.path.exists(self.pending_path):
                os.remove(self.pending_path)
            self.ensure_pending_file()
            tree = ET.parse(self.pending_path)
            root = tree.getroot()

        items = []
        for mark in root.findall("mark"):
            items.append({
                "unique_id": mark.findtext("unique_id", "").strip(),
                "serial_no": self.safe_int(mark.findtext("serial_no", "0")),
                "employee_no": mark.findtext("employee_no", "").strip(),
                "name": mark.findtext("name", "").strip(),
                "time": mark.findtext("time", "").strip(),
                "attendance_status": mark.findtext("attendance_status", "").strip(),
                "label": mark.findtext("label", "").strip(),
                "verify_mode": mark.findtext("verify_mode", "").strip(),
                "door_no": mark.findtext("door_no", "").strip(),
                "card_reader_no": mark.findtext("card_reader_no", "").strip(),
                "major": mark.findtext("major", "").strip(),
                "minor": mark.findtext("minor", "").strip(),
            })

        return items

    def save_pending_marks(self, items):
        root = ET.Element("pending_marks")
        root.set("count", str(len(items)))
        root.set("generated_at", self.now_local().isoformat())

        for item in sorted(items, key=lambda x: self.safe_int(x.get("serial_no", 0))):
            self.dict_to_mark_element(root, item)

        with open(self.pending_path, "wb") as f:
            f.write(self.prettify_xml(root))

    def clear_pending_marks(self):
        root = ET.Element("pending_marks")
        root.set("count", "0")
        root.set("generated_at", self.now_local().isoformat())

        with open(self.pending_path, "wb") as f:
            f.write(self.prettify_xml(root))

    # =========================================================
    # OUTPUTS
    # =========================================================
    def save_json_output(self, data):
        with open(self.output_json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)

    def save_marks_xml(self, items, previous_last_serial_no, output_mode):
        root = ET.Element("marks")
        root.set("generated_at", self.now_local().isoformat())
        root.set("previous_last_serial_no", str(previous_last_serial_no))
        root.set("count", str(len(items)))
        root.set("mode", str(output_mode))

        for item in items:
            self.dict_to_mark_element(root, item)

        with open(self.output_xml_path, "wb") as f:
            f.write(self.prettify_xml(root))