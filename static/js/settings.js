// Settings page JavaScript

class SettingsManager {
    constructor() {
        this.initializeEventListeners();
        this.loadSettings();
    }

    initializeEventListeners() {
        document.getElementById('settings-form').addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveSettings();
        });

        document.getElementById('test-connection').addEventListener('click', () => {
            this.testConnection();
        });

        document.getElementById('load-defaults').addEventListener('click', () => {
            this.loadSettings();
        });
    }

    async loadSettings() {
        try {
            const response = await fetch('/api/settings');
            const data = await response.json();

            if (data.success) {
                const settings = data.settings;
                document.getElementById('tubearchivist-url').value = settings.tubearchivist_url || '';
                document.getElementById('tubearchivist-host').value = settings.tubearchivist_host || '';
                document.getElementById('tubearchivist-token').value = settings.tubearchivist_token || '';
                
                this.showAlert('Settings loaded successfully', 'success');
            } else {
                this.showAlert('Failed to load settings: ' + data.error, 'danger');
            }
        } catch (error) {
            this.showAlert('Error loading settings: ' + error.message, 'danger');
        }
    }

    async saveSettings() {
        const saveButton = document.getElementById('save-settings');
        const originalText = saveButton.innerHTML;
        
        try {
            saveButton.innerHTML = '<i class="bi bi-hourglass-split"></i> Saving...';
            saveButton.disabled = true;

            const formData = new FormData(document.getElementById('settings-form'));
            const settings = Object.fromEntries(formData.entries());

            const response = await fetch('/api/settings', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(settings)
            });

            const data = await response.json();

            if (data.success) {
                this.showAlert('Settings saved successfully!', 'success');
            } else {
                this.showAlert('Failed to save settings: ' + data.error, 'danger');
            }
        } catch (error) {
            this.showAlert('Error saving settings: ' + error.message, 'danger');
        } finally {
            saveButton.innerHTML = originalText;
            saveButton.disabled = false;
        }
    }

    async testConnection() {
        const testButton = document.getElementById('test-connection');
        const originalText = testButton.innerHTML;
        
        try {
            testButton.innerHTML = '<i class="bi bi-hourglass-split"></i> Testing...';
            testButton.disabled = true;

            // First save current settings
            const formData = new FormData(document.getElementById('settings-form'));
            const settings = Object.fromEntries(formData.entries());

            await fetch('/api/settings', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(settings)
            });

            // Then test the connection by attempting a sync
            const response = await fetch('/api/sync/tubearchivist', {
                method: 'POST'
            });

            const data = await response.json();

            if (response.ok && data.success) {
                this.showAlert(`Connection successful! Found ${data.channels_synced} channels.`, 'success');
            } else {
                this.showAlert(`Connection failed: ${data.error || 'Unknown error'}`, 'danger');
            }
        } catch (error) {
            this.showAlert('Connection test failed: ' + error.message, 'danger');
        } finally {
            testButton.innerHTML = originalText;
            testButton.disabled = false;
        }
    }

    showAlert(message, type) {
        // Remove existing alerts
        const existingAlerts = document.querySelectorAll('.alert');
        existingAlerts.forEach(alert => alert.remove());

        // Create new alert
        const alertDiv = document.createElement('div');
        alertDiv.className = `alert alert-${type} alert-dismissible fade show`;
        alertDiv.innerHTML = `
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;

        // Insert at the top of the container
        const container = document.querySelector('.container-fluid .row .col-12');
        container.insertBefore(alertDiv, container.firstChild.nextSibling);

        // Auto-dismiss after 5 seconds
        setTimeout(() => {
            if (alertDiv.parentNode) {
                alertDiv.remove();
            }
        }, 5000);
    }
}

// Initialize when page loads
document.addEventListener('DOMContentLoaded', () => {
    new SettingsManager();
});