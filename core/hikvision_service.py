import requests
import xml.etree.ElementTree as ET

from datetime import datetime
from requests.auth import HTTPDigestAuth


class HikvisionService:
    def __init__(self, config):
        self.config = config

    def safe_int(self, value, default=0):
        try:
            return int(value)
        except Exception:
            return default

    def parse_bool(self, value, default=False):
        if value is None:
            return default
        return str(value).strip().lower() in ("true", "1", "yes", "si", "sí")

    def normalize_base_url(self, base_url):
        value = str(base_url or "").strip().rstrip("/")
        if value and not value.startswith(("http://", "https://")):
            value = "http://" + value
        return value

    def now_local(self):
        return datetime.now().astimezone()

    def iso_with_offset(self, dt):
        value = dt.astimezone().strftime("%Y-%m-%dT%H:%M:%S%z")
        return "{}:{}".format(value[:-2], value[-2:])

    def build_today_range(self):
        now = self.now_local()
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = now.replace(hour=23, minute=59, second=59, microsecond=0)
        return self.iso_with_offset(start), self.iso_with_offset(end)

    def _find_text_ignore_namespace(self, root, tag_name):
        for elem in root.iter():
            if elem.tag.endswith(tag_name):
                return (elem.text or "").strip()
        return ""

    def test_connection(self):
        base_url = self.normalize_base_url(self.config.get("base_url", ""))
        username = str(self.config.get("username", "")).strip()
        password = str(self.config.get("password", "")).strip()

        if not base_url:
            raise ValueError("Falta Base URL en la configuración")
        if not username:
            raise ValueError("Falta Usuario en la configuración")
        if not password:
            raise ValueError("Falta Contraseña en la configuración")

        url = "{}/ISAPI/System/deviceInfo".format(base_url)

        response = requests.get(
            url,
            auth=HTTPDigestAuth(username, password),
            timeout=10,
        )

        response.raise_for_status()

        content_type = response.headers.get("Content-Type", "")
        body = response.text

        device_model = ""
        device_name = ""
        device_serial = ""

        if "xml" in content_type.lower():
            try:
                root = ET.fromstring(body)
                device_name = self._find_text_ignore_namespace(root, "deviceName")
                device_model = self._find_text_ignore_namespace(root, "model")
                device_serial = self._find_text_ignore_namespace(root, "serialNumber")
            except Exception:
                pass

        return {
            "ok": True,
            "message": "Conexión exitosa con el biométrico",
            "device_name": device_name,
            "device_model": device_model,
            "device_serial": device_serial,
            "status_code": response.status_code,
        }

    def consultar_marcaciones(self):
        base_url = self.normalize_base_url(self.config.get("base_url", ""))
        username = str(self.config.get("username", "")).strip()
        password = str(self.config.get("password", "")).strip()
        employee_no = str(self.config.get("employee_no", "")).strip()
        page_size = self.safe_int(self.config.get("max_results", "30"), 30)
        timeout = self.safe_int(self.config.get("request_timeout", "30"), 30)

        if not base_url:
            raise ValueError("Falta Base URL en la configuración")
        if not username:
            raise ValueError("Falta Usuario en la configuración")
        if not password:
            raise ValueError("Falta Contraseña en la configuración")
        if page_size <= 0:
            page_size = 30
        if timeout <= 0:
            timeout = 30

        start_time, end_time = self.build_today_range()
        search_position = 0
        total_matches = 0
        all_events = []

        search_id = "python-sync-{}".format(self.now_local().strftime("%Y%m%d%H%M%S"))
        url = "{}/ISAPI/AccessControl/AcsEvent?format=json".format(base_url)

        while True:
            payload = {
                "AcsEventCond": {
                    "searchID": search_id,
                    "searchResultPosition": search_position,
                    "maxResults": page_size,
                    "major": 0,
                    "minor": 0,
                    "startTime": start_time,
                    "endTime": end_time,
                }
            }

            if employee_no:
                payload["AcsEventCond"]["employeeNoString"] = employee_no

            response = requests.post(
                url,
                auth=HTTPDigestAuth(username, password),
                headers={"Content-Type": "application/json"},
                json=payload,
                timeout=timeout,
            )

            response.raise_for_status()
            data = response.json()

            acs_event = data.get("AcsEvent", {})
            page_events = acs_event.get("InfoList", []) or []
            current_total = self.safe_int(acs_event.get("totalMatches", 0))
            current_count = self.safe_int(acs_event.get("numOfMatches", 0))

            if current_total > total_matches:
                total_matches = current_total

            if not page_events or current_count == 0:
                break

            all_events.extend(page_events)
            search_position += len(page_events)

            if total_matches and search_position >= total_matches:
                break

        all_events.sort(key=lambda x: self.safe_int(x.get("serialNo")))

        return {
            "AcsEvent": {
                "searchID": search_id,
                "totalMatches": total_matches,
                "responseStatusStrg": "OK",
                "numOfMatches": len(all_events),
                "InfoList": all_events,
            }
        }

    def get_all_events(self, data):
        return data.get("AcsEvent", {}).get("InfoList", []) or []

    def get_max_serial(self, events):
        if not events:
            return 0
        return max(self.safe_int(item.get("serialNo")) for item in events)

    def es_marcacion_valida(self, item):
        employee_no = str(item.get("employeeNoString") or "").strip()
        attendance_status = str(item.get("attendanceStatus") or "").strip()
        name = str(item.get("name") or "").strip()
        return bool(employee_no and attendance_status and name)

    def extract_valid_events(self, events):
        validos = [item for item in events if self.es_marcacion_valida(item)]
        validos.sort(key=lambda x: self.safe_int(x.get("serialNo")))
        return validos

    def filter_new_valid_events(self, valid_events, last_serial_no):
        nuevos = []

        for item in valid_events:
            serial_no = self.safe_int(item.get("serialNo"))
            if serial_no <= last_serial_no:
                continue
            nuevos.append(item)

        nuevos.sort(key=lambda x: self.safe_int(x.get("serialNo")))
        return nuevos

    def event_to_dict(self, item):
        serial_no = self.safe_int(item.get("serialNo"))
        employee_no = str(item.get("employeeNoString", "")).strip()

        return {
            "unique_id": "{}_{}".format(employee_no, serial_no),
            "serial_no": serial_no,
            "employee_no": employee_no,
            "name": str(item.get("name", "")).strip(),
            "time": str(item.get("time", "")).strip(),
            "attendance_status": str(item.get("attendanceStatus", "")).strip(),
            "label": str(item.get("label", "")).strip(),
            "verify_mode": str(item.get("currentVerifyMode", "")).strip(),
            "door_no": str(item.get("doorNo", "")).strip(),
            "card_reader_no": str(item.get("cardReaderNo", "")).strip(),
            "major": str(item.get("major", "")).strip(),
            "minor": str(item.get("minor", "")).strip(),
        }