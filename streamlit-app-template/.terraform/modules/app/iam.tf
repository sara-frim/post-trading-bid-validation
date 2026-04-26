resource "google_service_account" "service" {
  account_id   = "svc-streamlit-app-template"
  display_name = "Streamlit App Template Service Account"
  description  = "Dummy service account for Streamlit App Template"
}
