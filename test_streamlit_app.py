import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from inventario_desktop import database
from inventario_desktop.services import register_bag


PROJECT_ROOT = Path(__file__).resolve().parents[2]
APP_PATH = PROJECT_ROOT / "streamlit_app.py"


class StreamlitAppTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.environment = patch.dict(
            os.environ,
            {"LOCALAPPDATA": self.temporary_directory.name},
        )
        self.environment.start()
        database.initialize_database()

    def tearDown(self):
        self.environment.stop()
        self.temporary_directory.cleanup()

    def _run_app(self):
        return AppTest.from_file(str(APP_PATH), default_timeout=10).run()

    def test_registration_is_visible_without_admin_login(self):
        app = self._run_app()

        self.assertFalse(app.exception)
        self.assertTrue(
            any(
                caption.value == "Desenvolvido por Kayque Tavares Gomes"
                for caption in app.caption
            )
        )
        self.assertEqual(len(app.segmented_control), 0)
        labels = [widget.label for widget in app.text_input]
        registration_labels = {
            "CÓDIGO DO MATERIAL",
            "PESO (KG)",
            "ID DA ETIQUETA",
        }
        self.assertEqual(
            [label for label in labels if label in registration_labels],
            ["CÓDIGO DO MATERIAL", "PESO (KG)", "ID DA ETIQUETA"],
        )

        app.text_input(key="material_code").set_value("4000000416").run()
        self.assertTrue(any(item.value == "PRONTO PARA REGISTRAR" for item in app.success))
        self.assertFalse(
            any("A data e a hora serão preenchidas automaticamente." in item.value for item in app.success)
        )
        app.text_input(key="weight_kg").set_value("0125,50").run()
        app.text_input(key="label_id").set_value("12345A67890").run()
        app.button(key="register_bag_button").click().run()

        self.assertFalse(app.exception)
        self.assertEqual(len(database.query_bags()), 1)
        self.assertEqual(database.query_bags()[0]["label_id"], "12345A67890")

        app.text_input(key="label_id").set_value("12345a67890").run()
        self.assertEqual(app.session_state["label_id"], "")
        self.assertEqual(
            [error.value for error in app.error],
            ["ID DA ETIQUETA INVÁLIDO"],
        )
        self.assertTrue(app.button(key="register_bag_button").disabled)

        app.text_input(key="material_code").set_value("4000002859").run()
        self.assertTrue(
            any("COMPOSTO PÓ ROSCAVEL" in item.value for item in app.markdown)
        )

    def test_registration_accepts_one_to_four_integer_digits_in_weight(self):
        app = self._run_app()
        app.text_input(key="material_code").set_value("4000000416").run()
        app.text_input(key="weight_kg").set_value("1234.56").run()
        app.text_input(key="label_id").set_value("12345W67890").run()
        app.button(key="register_bag_button").click().run()

        self.assertFalse(app.exception)
        self.assertEqual(len(database.query_bags()), 1)
        self.assertEqual(database.query_bags()[0]["weight"], "1234.56")

        app.text_input(key="material_code").set_value("4000000416").run()
        app.text_input(key="weight_kg").set_value("123.45").run()
        app.text_input(key="label_id").set_value("12345I67890").run()
        app.button(key="register_bag_button").click().run()

        self.assertFalse(app.exception)
        self.assertEqual(len(database.query_bags()), 2)
        self.assertIn("123.45", [record["weight"] for record in database.query_bags()])

    def test_weight_accepts_both_requested_formats(self):
        app = self._run_app()
        app.text_input(key="material_code").set_value("4000000416").run()

        app.text_input(key="weight_kg").set_value("1123.00").run()
        app.text_input(key="label_id").set_value("123456789A1").run()
        app.button(key="register_bag_button").click().run()

        self.assertFalse(app.exception)
        app.text_input(key="material_code").set_value("4000000416").run()
        app.text_input(key="weight_kg").set_value("1.149,00").run()
        app.text_input(key="label_id").set_value("12345A67890").run()
        app.button(key="register_bag_button").click().run()

        self.assertFalse(app.exception)
        app.text_input(key="material_code").set_value("4000000416").run()
        app.text_input(key="weight_kg").set_value("917.50").run()
        app.text_input(key="label_id").set_value("91750A12345").run()
        app.button(key="register_bag_button").click().run()

        self.assertFalse(app.exception)
        app.text_input(key="material_code").set_value("4000000416").run()
        app.text_input(key="weight_kg").set_value("917,50").run()
        app.text_input(key="label_id").set_value("91750B12345").run()
        app.button(key="register_bag_button").click().run()

        self.assertFalse(app.exception)
        self.assertEqual(
            sorted(record["weight"] for record in database.query_bags()),
            ["1123.00", "1149.00", "917.50", "917.50"],
        )

    def test_registration_requires_ten_digit_code_and_at_least_one_letter_in_label_id(self):
        app = self._run_app()
        app.text_input(key="material_code").set_value("400000416").run()
        self.assertEqual(app.session_state["material_code"], "")
        self.assertEqual([item.value for item in app.error], ["CÓDIGO DE MATERIAL ERRADO"])

        app.text_input(key="material_code").set_value("400000041X").run()
        self.assertEqual(app.session_state["material_code"], "")
        self.assertEqual([item.value for item in app.error], ["CÓDIGO DE MATERIAL ERRADO"])

        app.text_input(key="material_code").set_value("4000000416").run()
        app.text_input(key="weight_kg").set_value("1234,56").run()
        app.text_input(key="label_id").set_value("12345678901").run()
        self.assertEqual(app.session_state["label_id"], "")
        self.assertEqual([item.value for item in app.error], ["ID DA ETIQUETA INVÁLIDO"])
        self.assertTrue(app.button(key="register_bag_button").disabled)

        app.text_input(key="label_id").set_value("1234567890").run()
        self.assertEqual(app.session_state["label_id"], "")
        self.assertEqual([item.value for item in app.error], ["ID DA ETIQUETA INVÁLIDO"])
        self.assertTrue(app.button(key="register_bag_button").disabled)

        app.text_input(key="label_id").set_value("I000529426").run()
        self.assertFalse(app.button(key="register_bag_button").disabled)
        app.button(key="register_bag_button").click().run()

        self.assertFalse(app.exception)
        self.assertEqual(len(database.query_bags()), 1)
        self.assertEqual(database.query_bags()[0]["label_id"], "I000529426")

    def test_label_id_accepts_10_to_15_characters_with_letters(self):
        app = self._run_app()
        app.text_input(key="material_code").set_value("4000000416").run()
        app.text_input(key="weight_kg").set_value("1234,56").run()

        app.text_input(key="label_id").set_value("I000529426").run()
        self.assertFalse(app.button(key="register_bag_button").disabled)

        app.text_input(key="label_id").set_value("123456789A12").run()
        self.assertFalse(app.button(key="register_bag_button").disabled)

        app.text_input(key="label_id").set_value("12AB456789012").run()
        self.assertFalse(app.button(key="register_bag_button").disabled)

        app.text_input(key="label_id").set_value("123456789A123456").run()
        self.assertEqual(app.session_state["label_id"], "")
        self.assertEqual([item.value for item in app.error], ["ID DA ETIQUETA INVÁLIDO"])

    def test_invalid_barcode_does_not_remain_in_material_code_field(self):
        app = self._run_app()
        app.text_input(key="material_code").set_value("4000000416EXTRA").run()

        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["material_code"], "")
        self.assertEqual([item.value for item in app.error], ["CÓDIGO DE MATERIAL ERRADO"])

        unknown_code = "9876543210"
        self.assertIsNone(database.find_material(unknown_code))
        app.text_input(key="material_code").set_value(unknown_code).run()

        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["material_code"], "")
        self.assertEqual([item.value for item in app.error], ["MATERIAL NÃO CADASTRADO"])

    def test_short_material_barcode_is_cleared_with_invalid_code_message(self):
        app = self._run_app()
        app.text_input(key="material_code").set_value("400000416").run()

        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["material_code"], "")
        self.assertEqual([item.value for item in app.error], ["CÓDIGO DE MATERIAL ERRADO"])

    def test_admin_pages_use_default_password_without_database_password(self):
        self.assertFalse(database.has_admin_password())
        app = self._run_app()

        app.text_input(key="admin_password").set_value("senha-incorreta")
        app.form_submit_button(key="admin_login_submit").click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.session_state["admin_authenticated"])
        self.assertEqual(len(app.segmented_control), 0)

        app.text_input(key="admin_password").set_value("10203040")
        app.form_submit_button(key="admin_login_submit").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(app.session_state["admin_authenticated"])
        self.assertEqual(
            app.segmented_control(key="app_page").value,
            "Novo registro",
        )

        app.segmented_control(key="app_page").set_value("Materiais").run()
        self.assertFalse(app.exception)
        self.assertTrue(
            any(heading.value == "Cadastro de materiais" for heading in app.subheader)
        )

        app.text_input(key="admin_material_code").set_value("4000000999")
        app.text_input(key="admin_material_description").set_value("MATERIAL DE TESTE")
        app.text_input(key="admin_material_category").set_value("PVC")
        app.form_submit_button(key="save_material_button").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(
            any(material["code"] == "4000000999" for material in database.list_materials())
        )

    def test_admin_can_enter_registration_values_manually(self):
        app = self._run_app()
        app.text_input(key="admin_password").set_value("10203040")
        app.form_submit_button(key="admin_login_submit").click().run()

        app.text_input(key="material_code").set_value("4000000416").run()
        app.text_input(key="weight_kg").set_value("917.50").run()
        app.text_input(key="label_id").set_value("QUALQUER-INFORMAÇÃO#!").run()

        self.assertFalse(app.button(key="register_bag_button").disabled)
        app.button(key="register_bag_button").click().run()

        self.assertFalse(app.exception)
        self.assertEqual(len(database.query_bags()), 1)
        self.assertEqual(
            database.query_bags()[0]["label_id"],
            "QUALQUER-INFORMAÇÃO#!",
        )

    def test_admin_registration_allows_duplicate_label_without_error(self):
        app = self._run_app()
        app.text_input(key="admin_password").set_value("10203040")
        app.form_submit_button(key="admin_login_submit").click().run()

        app.text_input(key="material_code").set_value("codigo-livre").run()
        app.text_input(key="weight_kg").set_value("peso-livre").run()
        app.text_input(key="label_id").set_value("ETIQ-LIVRE").run()
        app.button(key="register_bag_button").click().run()

        app.text_input(key="material_code").set_value("codigo-livre").run()
        app.text_input(key="weight_kg").set_value("peso-livre").run()
        app.text_input(key="label_id").set_value("ETIQ-LIVRE").run()
        app.button(key="register_bag_button").click().run()

        self.assertFalse(app.exception)
        self.assertEqual(len(database.query_bags()), 2)
        self.assertEqual([item.value for item in app.error], [])

        app.segmented_control(key="app_page").set_value("Histórico").run()
        self.assertFalse(app.exception)
        self.assertTrue(app.dataframe)

    def test_admin_can_delete_only_the_selected_history_record(self):
        first_id, _, _ = register_bag(
            "4000000416", "100.00", label_id="ETQ-ADMIN-001"
        )
        second_id, _, _ = register_bag(
            "4000000417", "200.00", label_id="ETQ-ADMIN-002"
        )
        app = self._run_app()

        app.text_input(key="admin_password").set_value("10203040")
        app.form_submit_button(key="admin_login_submit").click().run()
        app.segmented_control(key="app_page").set_value("Histórico").run()
        app.selectbox(key="history_selected_bag_id").set_value(first_id).run()
        app.checkbox(key="confirm_history_delete").check().run()
        app.button(key="delete_history_record_button").click().run()

        self.assertFalse(app.exception)
        self.assertEqual(
            [record["id"] for record in database.query_bags()],
            [second_id],
        )
