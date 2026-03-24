from core.file_service import FileService
from core.hikvision_service import HikvisionService


class BiometricSyncService:
    def __init__(self, base_dir="data"):
        self.base_dir = base_dir
        self.file_service = FileService(base_dir=base_dir)

    def parse_bool(self, value, default=False):
        if value is None:
            return default
        return str(value).strip().lower() in ("true", "1", "yes", "si", "sí")

    def load_config(self):
        return self.file_service.load_config()

    def save_config(self, config_data):
        self.file_service.save_config(config_data)
        return "Configuración guardada correctamente"

    def test_connection_with_config(self, config):
        hikvision_service = HikvisionService(config)
        result = hikvision_service.test_connection()

        parts = [result["message"]]

        if result.get("device_name"):
            parts.append("Nombre: {}".format(result["device_name"]))

        if result.get("device_model"):
            parts.append("Modelo: {}".format(result["device_model"]))

        if result.get("device_serial"):
            parts.append("Serial: {}".format(result["device_serial"]))

        return " | ".join(parts)

    def test_connection(self):
        config = self.load_config()
        return self.test_connection_with_config(config)

    def pending_item_es_valido(self, item):
        employee_no = str(item.get("employee_no") or "").strip()
        attendance_status = str(item.get("attendance_status") or "").strip()
        name = str(item.get("name") or "").strip()
        return bool(employee_no and attendance_status and name)

    def _run_sync(self, config):
        current_last_serial_no = 0

        try:
            state = self.file_service.load_state()
            current_last_serial_no = state["last_serial_no"]

            hikvision_service = HikvisionService(config)

            data = hikvision_service.consultar_marcaciones()
            self.file_service.save_json_output(data)

            all_events = hikvision_service.get_all_events(data)
            valid_events = hikvision_service.extract_valid_events(all_events)
            new_valid_events = hikvision_service.filter_new_valid_events(
                valid_events,
                current_last_serial_no
            )

            valid_items = [hikvision_service.event_to_dict(item) for item in valid_events]
            new_items = [hikvision_service.event_to_dict(item) for item in new_valid_events]

            max_serial_visto = hikvision_service.get_max_serial(all_events)
            nuevo_last_serial_no = max(current_last_serial_no, max_serial_visto)

            output_mode = str(config.get("xml_mode", "valid_today")).strip().lower()
            if output_mode not in ("valid_today", "incremental"):
                output_mode = "valid_today"

            if output_mode == "incremental":
                xml_items = new_items
            else:
                xml_items = valid_items

            self.file_service.save_marks_xml(
                xml_items,
                current_last_serial_no,
                output_mode
            )

            pending_items = self.file_service.load_pending_marks()
            pending_items = [
                item for item in pending_items
                if self.pending_item_es_valido(item)
            ]

            existing_ids = {item["unique_id"] for item in pending_items}
            inserted = 0

            for item in new_items:
                if item["unique_id"] not in existing_ids:
                    pending_items.append(item)
                    existing_ids.add(item["unique_id"])
                    inserted += 1

            self.file_service.save_pending_marks(pending_items)

            total_matches = data.get("AcsEvent", {}).get("totalMatches", 0)
            num_of_matches = data.get("AcsEvent", {}).get("numOfMatches", 0)

            mensaje = (
                "Consulta exitosa | "
                "Total matches: {} | "
                "Eventos recibidos: {} | "
                "Eventos válidos del día: {} | "
                "Eventos nuevos: {} | "
                "Insertados en cola: {} | "
                "Pendientes actuales: {} | "
                "Último serial visto: {} | "
                "Modo XML: {}"
            ).format(
                total_matches,
                num_of_matches,
                len(valid_items),
                len(new_items),
                inserted,
                len(pending_items),
                nuevo_last_serial_no,
                output_mode
            )

            self.file_service.save_state(
                nuevo_last_serial_no,
                "success",
                mensaje
            )

            return mensaje

        except Exception as e:
            error_message = "Error durante la consulta: {}".format(str(e))
            self.file_service.save_state(
                current_last_serial_no,
                "error",
                error_message
            )
            raise RuntimeError(error_message)

    def run_sync(self):
        config = self.load_config()
        return self._run_sync(config)

    def run_sync_with_config(self, config):
        return self._run_sync(config)

    def send_pending(self):
        config = self.load_config()
        pending_items = self.file_service.load_pending_marks()

        if not pending_items:
            return "No hay pendientes para enviar"

        cloud_enabled = self.parse_bool(config.get("cloud_enabled", "false"), False)
        destination_url = str(config.get("destination_url", "")).strip()

        if not cloud_enabled:
            return "Hay {} pendientes, pero la nube está deshabilitada".format(len(pending_items))

        if not destination_url:
            return "Hay {} pendientes, pero no hay destination_url configurada".format(len(pending_items))

        return "Envío a nube pendiente de implementación"