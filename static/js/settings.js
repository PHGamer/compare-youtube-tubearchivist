// Settings page JavaScript

class SettingsManager {
    constructor() {
        this.initializeEventListeners();
        this.loadSettings();
        this.loadYouTubeAccountInfo();
        this.loadTubeArchivistInstances();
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

        document.getElementById('clear-youtube-auth').addEventListener('click', () => {
            this.switchYouTubeAccount();
        });

        document.getElementById('add-ta-instance').addEventListener('click', () => {
            this.addTubeArchivistInstance();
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
                document.getElementById('channel-pagination').checked = (settings.channel_list_mode || 'paginated') === 'paginated';
                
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
            settings.channel_list_mode = document.getElementById('channel-pagination').checked ? 'paginated' : 'full';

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
            settings.channel_list_mode = document.getElementById('channel-pagination').checked ? 'paginated' : 'full';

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

    async loadYouTubeAccountInfo() {
        const statusDiv = document.getElementById('youtube-auth-status');
        const clearButton = document.getElementById('clear-youtube-auth');
        
        try {
            const response = await fetch('/api/youtube/account-info');
            const data = await response.json();
            
            if (data.authenticated && data.channel) {
                const channel = data.channel;
                statusDiv.innerHTML = `
                    <div class="d-flex align-items-center">
                        <div class="me-3">
                            <i class="bi bi-check-circle-fill text-success fs-4"></i>
                        </div>
                        <div>
                            <h6 class="mb-1">Authenticated as: ${channel.title}</h6>
                            <p class="text-muted mb-0">
                                <i class="bi bi-at"></i> ${channel.handle} 
                                <span class="mx-2">•</span>
                                <i class="bi bi-people"></i> ${channel.subscriber_count} subscribers
                            </p>
                        </div>
                    </div>
                `;
                clearButton.disabled = false;
            } else {
                statusDiv.innerHTML = `
                    <div class="d-flex align-items-center">
                        <div class="me-3">
                            <i class="bi bi-exclamation-circle-fill text-warning fs-4"></i>
                        </div>
                        <div>
                            <h6 class="mb-1">Not Authenticated</h6>
                            <p class="text-muted mb-0">YouTube authentication required for syncing subscriptions</p>
                        </div>
                    </div>
                `;
                clearButton.disabled = true;
            }
        } catch (error) {
            statusDiv.innerHTML = `
                <div class="d-flex align-items-center">
                    <div class="me-3">
                        <i class="bi bi-x-circle-fill text-danger fs-4"></i>
                    </div>
                    <div>
                        <h6 class="mb-1">Error Loading Account Info</h6>
                        <p class="text-muted mb-0">${error.message}</p>
                    </div>
                </div>
            `;
            clearButton.disabled = true;
        }
    }

    async switchYouTubeAccount() {
        const clearButton = document.getElementById('clear-youtube-auth');
        const originalText = clearButton.innerHTML;
        
        if (!confirm('This will clear your current YouTube authentication and require you to sign in again. Continue?')) {
            return;
        }
        
        try {
            clearButton.innerHTML = '<i class="bi bi-hourglass-split"></i> Clearing...';
            clearButton.disabled = true;
            
            const response = await fetch('/api/youtube/clear-auth', {
                method: 'POST'
            });
            
            const data = await response.json();
            
            if (data.success) {
                this.showAlert('YouTube authentication cleared. You can now authenticate with a different account.', 'success');
                this.loadYouTubeAccountInfo(); // Refresh the display
            } else {
                this.showAlert('Failed to clear authentication: ' + data.error, 'danger');
            }
        } catch (error) {
            this.showAlert('Error clearing authentication: ' + error.message, 'danger');
        } finally {
            clearButton.innerHTML = originalText;
        }
    }

    async loadTubeArchivistInstances() {
        try {
            const response = await fetch('/api/tubearchivist/instances');
            const instances = await response.json();
            const container = document.getElementById('ta-instance-list');

            if (instances.length === 0) {
                container.innerHTML = '<div class="text-muted">No TubeArchivist locations configured.</div>';
                return;
            }

            container.innerHTML = instances.map(instance => `
                <div class="border rounded p-3" data-instance-id="${instance.id}">
                    <div class="row g-2">
                        <div class="col-md-2"><input class="form-control ta-name" value="${this.escapeHtml(instance.name)}" aria-label="Location name"></div>
                        <div class="col-md-3"><input class="form-control ta-url" value="${this.escapeHtml(instance.url)}" aria-label="Location URL"></div>
                        <div class="col-md-2"><input class="form-control ta-host" value="${this.escapeHtml(instance.host_header || '')}" placeholder="Host header" aria-label="Host header"></div>
                        <div class="col-md-3"><input type="password" class="form-control ta-token" placeholder="Existing token kept if blank" aria-label="API token"></div>
                        <div class="col-md-2 d-flex gap-2 align-items-center">
                            <div class="form-check form-switch"><input class="form-check-input ta-enabled" type="checkbox" ${instance.enabled ? 'checked' : ''} aria-label="Enabled"></div>
                            <button type="button" class="btn btn-sm btn-primary ta-save">Save</button>
                            <button type="button" class="btn btn-sm btn-outline-danger ta-delete"><i class="bi bi-trash"></i></button>
                        </div>
                    </div>
                </div>
            `).join('');

            container.querySelectorAll('.ta-save').forEach(button => {
                button.addEventListener('click', () => this.saveTubeArchivistInstance(button.closest('[data-instance-id]')));
            });
            container.querySelectorAll('.ta-delete').forEach(button => {
                button.addEventListener('click', () => this.deleteTubeArchivistInstance(button.closest('[data-instance-id]')));
            });
        } catch (error) {
            this.showAlert('Error loading TubeArchivist locations: ' + error.message, 'danger');
        }
    }

    async addTubeArchivistInstance() {
        const name = prompt('Location name (for example: Old NAS)');
        if (!name) return;
        const url = prompt('TubeArchivist URL (for example: http://macro-nas.local:8000)');
        if (!url) return;
        const token = prompt('TubeArchivist API token');
        if (!token) return;

        const response = await fetch('/api/tubearchivist/instances', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({name: name.trim(), url: url.trim(), host_header: new URL(url).hostname, token: token.trim()})
        });
        const data = await response.json();
        if (response.ok) {
            this.showAlert('TubeArchivist location added', 'success');
            await this.loadTubeArchivistInstances();
        } else {
            this.showAlert(data.error || 'Failed to add location', 'danger');
        }
    }

    async saveTubeArchivistInstance(card) {
        const id = card.dataset.instanceId;
        const token = card.querySelector('.ta-token').value.trim();
        const payload = {
            name: card.querySelector('.ta-name').value.trim(),
            url: card.querySelector('.ta-url').value.trim(),
            host_header: card.querySelector('.ta-host').value.trim(),
            enabled: card.querySelector('.ta-enabled').checked,
            token: token
        };

        if (!payload.name || !payload.url) {
            this.showAlert('Name and URL are required.', 'danger');
            return;
        }

        const response = await fetch(`/api/tubearchivist/instances/${id}`, {
            method: 'PUT',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(payload)
        });
        if (response.ok) {
            this.showAlert('TubeArchivist location saved', 'success');
            await this.loadTubeArchivistInstances();
        } else {
            const data = await response.json();
            this.showAlert(data.error || 'Failed to save location', 'danger');
        }
    }

    async deleteTubeArchivistInstance(card) {
        if (!confirm('Delete this TubeArchivist location?')) return;
        const response = await fetch(`/api/tubearchivist/instances/${card.dataset.instanceId}`, {method: 'DELETE'});
        if (response.ok) {
            this.showAlert('TubeArchivist location deleted', 'success');
            await this.loadTubeArchivistInstances();
        }
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text || '';
        return div.innerHTML;
    }
}

// Initialize when page loads
document.addEventListener('DOMContentLoaded', () => {
    new SettingsManager();
});