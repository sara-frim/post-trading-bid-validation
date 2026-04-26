# [Your App Name]

> A modern Streamlit application template for data visualization and analysis

## 📋 Prerequisites

Before you begin, ensure you have the following installed:

- **Python 3.13** or higher
- **uv** package manager
- **Docker** (for containerized deployment)

## 🚀 Running Locally

1. **Clone the repository:**

   ```bash
   git clone <repository-url>
   cd <your-app-name>
   ```

2. **Install dependencies using uv:**

   ```bash
   uv sync --all-extras
   ```

3. **Run the application:**

   ```bash
   uv run streamlit run app.py
   ```

4. **Access the application:**

   Open your browser and navigate to [http://localhost:8501](http://localhost:8501)

## 🌐 Deploy to Development Environment

### Step 1: Configure Application Settings

In `.terraform/modules/app/cloud_run.tf`, update the following:

- **name** - This will be part of the URL
- **description** - Brief description of your app
- **code-repo** - Your repository name

### Step 2: Configure IAM Settings

In `.terraform/modules/app/iam.tf`, update:

- **account_id** - Service account identifier
- **display_name** - Human-readable name
- **description** - Service account description

### Step 3: Deploy to GCP

Follow the standard GCP deployment process:

📖 [Deployment Guidelines](https://ingridcapacity.atlassian.net/wiki/spaces/Data/pages/245432324/Github+Guidelines#Deployment)

### Step 4: Configure Access Permissions

In `.terraform/modules/app/cloud_run.tf`, add the following at the bottom of the `module "app" {}` block:

```hcl
access = {
  public = true
  roles  = []
  groups = []
}
monitoring = {
  enabled = false
}
```

> **Note:** Adjust the `access` settings based on who in your organization should have permission to view the application.

### Step 5: Access Your Application

Your development application will be available at:

**`https://{name}.dev-app.ingridcapacity.tech`**

## 🚢 Deploy to Production Environment

### Step 1: Create Production Configuration

Copy the development configuration:

```bash
cp -r .terraform/dev-optimization-platform .terraform/prod-optimization-platform
```

### Step 2: Deploy to Production

Follow the standard GCP deployment process for production.

### Step 3: Access Production Application

Your production application will be available at:

**`https://{name}.app.ingridcapacity.tech`**
