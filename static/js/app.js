// YouTube vs TubeArchivist Channel Comparison App

class ChannelComparisonApp {
    constructor() {
        this.channels = [];
        this.currentFilter = 'all';
        this.currentSort = { field: 'name', order: 'asc' };
        this.selectedChannels = new Set();
        this.pageSize = 50;
        this.pageOffset = 0;
        this.totalChannels = 0;
        this.channelListMode = 'paginated';
        this.columnFilters = {};
        this.filterTimer = null;
        
        // Static default icon data URL
        this.defaultIconUrl = 'data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iNDAiIGhlaWdodD0iNDAiIHZpZXdCb3g9IjAgMCA0MCA0MCIgZmlsbD0ibm9uZSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj4KPGNpcmNsZSBjeD0iMjAiIGN5PSIyMCIgcj0iMjAiIGZpbGw9IiNlOWVjZWYiLz4KPHN2ZyB3aWR0aD0iMjQiIGhlaWdodD0iMjQiIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbD0ibm9uZSIgeD0iOCIgeT0iOCI+CjxwYXRoIGQ9Im0xMiAyYTUgNSAwIDAgMC01IDUgNSA1IDAgMCAwIDUgNSA1IDUgMCAwIDAgNS01IDUgNSAwIDAgMC01LTV6bTAgM2EyIDIgMCAxIDEgMCA0IDIgMiAwIDAgMSAwLTR6bTAgMTZhOS45NiA5Ljk2IDAgMCAwLTcuNzQtNC4xNSA0IDQgMCAwIDEgNy43NC0uNDUgNCA0IDAgMCAxIDcuNzQuNDVBOS45NiA5Ljk2IDAgMCAwIDEyIDIxeiIgZmlsbD0iIzZjNzU3ZCIvPgo8L3N2Zz4KPC9zdmc+';
        
        this.initializeEventListeners();
        this.loadChannelListMode();
    }

    async loadChannelListMode() {
        try {
            const response = await fetch('/api/settings');
            const data = await response.json();
            if (data.success) {
                this.channelListMode = data.settings.channel_list_mode || 'paginated';
            }
        } catch (error) {
            console.warn('Could not load channel list mode:', error);
        }

        try {
            const instancesResponse = await fetch('/api/tubearchivist/instances');
            const instances = await instancesResponse.json();
            const hasEnabledInstance = instances.some(instance => instance.enabled);
            document.getElementById('sync-tubearchivist').disabled = !hasEnabledInstance;
            document.getElementById('sync-both').disabled = !hasEnabledInstance;
        } catch (error) {
            console.warn('Could not load TubeArchivist instances:', error);
        }

        await this.loadChannels();
    }
    
    initializeEventListeners() {
        // Sync buttons
        document.getElementById('sync-youtube').addEventListener('click', () => this.syncYouTube());
        document.getElementById('sync-tubearchivist').addEventListener('click', () => this.syncTubeArchivist());
        document.getElementById('sync-both').addEventListener('click', () => this.syncBoth());
        
        // Filter dropdown
        document.getElementById('filter-select').addEventListener('change', (e) => {
            this.currentFilter = e.target.value;
            this.pageOffset = 0;
            this.loadChannels();
        });
        
        // Generate list button
        document.getElementById('generate-list').addEventListener('click', () => this.generateList());
        
        // Select all checkbox
        document.getElementById('select-all').addEventListener('change', (e) => this.selectAll(e.target.checked));
        
        // Sort headers
        document.querySelectorAll('.sortable').forEach(header => {
            header.addEventListener('click', () => this.sortBy(header.dataset.sort));
        });
        
        // Copy list button
        document.getElementById('copy-list').addEventListener('click', () => this.copyToClipboard());
        
        // Auth modal submit button
        document.getElementById('submit-auth-code').addEventListener('click', () => this.submitAuthCode());
        
        // Status badge click handlers
        this.setupStatusBadgeHandlers();
        
        // Delete selected button
        document.getElementById('delete-selected').addEventListener('click', () => this.deleteSelected());
        document.getElementById('previous-page').addEventListener('click', () => {
            this.pageOffset = Math.max(0, this.pageOffset - this.pageSize);
            this.loadChannels();
        });
        document.getElementById('next-page').addEventListener('click', () => {
            if (this.pageOffset + this.pageSize < this.totalChannels) {
                this.pageOffset += this.pageSize;
                this.loadChannels();
            }
        });
        
        // Column filters (name, count, status)
        document.querySelectorAll('.column-filter').forEach(filter => {
            const eventName = filter.tagName === 'SELECT' ? 'change' : 'input';
            filter.addEventListener(eventName, () => {
                const column = filter.dataset.column;
                this.columnFilters[column] = filter.value;
                this.pageOffset = 0;
                clearTimeout(this.filterTimer);
                this.filterTimer = setTimeout(() => this.loadChannels(), 250);
            });
        });
        
        // Clear filters button
        document.getElementById('clear-filters').addEventListener('click', () => {
            document.querySelectorAll('.column-filter').forEach(filter => {
                filter.value = '';
            });
            this.columnFilters = {};
            this.pageOffset = 0;
            this.loadChannels();
        });
    }
    
    setupStatusBadgeHandlers() {
        // Use event delegation for dynamically added status badges
        document.addEventListener('click', (e) => {
            if (!(e.target instanceof Element)) return;
            if (e.target.closest('.status-badge.clickable, .status-icon')) {
                const target = e.target.closest('.status-badge.clickable, .status-icon');
                const service = target.dataset.service;
                const channelId = target.dataset.channelId;
                const publicUrl = target.dataset.publicUrl;

                if (service && channelId) {
                    this.openChannelLink(service, channelId, publicUrl);
                }
            }
        });

        // Handle hover positioning for "both" badges
        document.addEventListener('mouseenter', (e) => {
            if (!(e.target instanceof Element)) return;
            if (e.target.closest('.status-badge-container')) {
                const container = e.target.closest('.status-badge-container');
                const badge = container.querySelector('.status-badge');
                const icons = container.querySelector('.status-hover-icons');

                if (badge && icons) {
                    const rect = badge.getBoundingClientRect();
                    icons.style.left = rect.left + (rect.width / 2) + 'px';
                    icons.style.top = rect.top + 'px';
                }
            }
        }, true);
    }
    
    openChannelLink(service, channelId, publicUrl) {
        let url;
        
        if (service === 'youtube') {
            url = `https://www.youtube.com/channel/${channelId}`;
        } else if (service === 'tubearchivist') {
            // Use the instance public URL directly
            url = publicUrl ? `${publicUrl.replace(/\/$/, '')}/channel/${channelId}/` : `http://localhost:8000/channel/${channelId}/`;
            window.open(url, '_blank');
            return; // Exit early since we're handling the window.open directly
        } else {
            console.error('Unknown service:', service);
            return;
        }
        
        window.open(url, '_blank');
    }
    
    async showAuthModal() {
        try {
            // Get auth URL
            const response = await fetch('/api/auth/url');
            const data = await response.json();
            
            if (!response.ok) {
                throw new Error(data.error || 'Failed to get auth URL');
            }
            
            // Update modal with auth URL and show it
            document.getElementById('auth-url-link').href = data.auth_url;
            document.getElementById('auth-url-display').textContent = data.auth_url;
            
            const modal = new bootstrap.Modal(document.getElementById('authModal'));
            modal.show();
            
        } catch (error) {
            this.showAlert('Error getting auth URL: ' + error.message, 'danger');
        }
    }
    
    async submitAuthCode() {
        const authCode = document.getElementById('auth-code-input').value.trim();
        
        if (!authCode) {
            this.showAlert('Please enter the authorization code', 'warning');
            return;
        }
        
        try {
            const response = await fetch('/api/auth/code', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ code: authCode })
            });
            
            const result = await response.json();
            
            if (response.ok) {
                this.showAlert('Authentication successful!', 'success');
                bootstrap.Modal.getInstance(document.getElementById('authModal')).hide();
                document.getElementById('auth-code-input').value = '';
                
                // Now try YouTube sync
                setTimeout(() => this.syncYouTube(), 1000);
            } else {
                throw new Error(result.error || 'Authentication failed');
            }
            
        } catch (error) {
            this.showAlert('Authentication failed: ' + error.message, 'danger');
        }
    }
    
    async loadChannels() {
        try {
            const params = new URLSearchParams({
                filter: this.currentFilter,
                sort: this.currentSort.field,
                order: this.currentSort.order,
                limit: this.channelListMode === 'full' ? '0' : this.pageSize,
                offset: this.channelListMode === 'full' ? '0' : this.pageOffset,
                ...this.columnFilters // Add active column filters to request
            });
            
            // Include active name, status, and video-count column filters in channel API requests
            if (this.columnFilters.name) params.set('q', this.columnFilters.name);
            if (this.columnFilters.youtube_video_count) params.set('youtube_video_count', this.columnFilters.youtube_video_count);
            if (this.columnFilters.tubearchivist_video_count) params.set('tubearchivist_video_count', this.columnFilters.tubearchivist_video_count);
            if (this.columnFilters.status) params.set('status', this.columnFilters.status);
            
            const response = await fetch(`/api/channels?${params}`);
            const result = await response.json();

            this.channels = Array.isArray(result) ? result : result.channels;
            this.totalChannels = Array.isArray(result) ? result.length : result.total;
            this.renderChannels();
            this.updateCounts();
            this.renderPagination();

        } catch (error) {
            this.showAlert('Error loading channels: ' + error.message, 'danger');
        }
    }
    
    renderChannels() {
        const tbody = document.getElementById('channels-tbody');
        
        if (this.channels.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="8" class="text-center text-muted py-5">
                        No channels found for current filter.
                    </td>
                </tr>
            `;
            return;
        }
        
        tbody.innerHTML = this.channels.map((channel, index) => `
            <tr>
                <td>${this.pageOffset + index + 1}</td>
                <td>
                    <input type="checkbox" class="form-check-input channel-select" 
                           value="${channel.id}" 
                           ${this.selectedChannels.has(channel.id) ? 'checked' : ''}>
                </td>
                <td>
                    <img src="${channel.icon_url || this.defaultIconUrl}" 
                         alt="${channel.name}" 
                         class="channel-icon"
                         onerror="this.src='${this.defaultIconUrl}'">
                </td>
                <td>
                    <strong>${this.escapeHtml(channel.name)}</strong>
                </td>
                <td>
                    <span class="badge bg-danger">
                        ${channel.youtube_video_count || 0}
                    </span>
                </td>
                <td>
                    <span class="badge bg-primary">
                        ${channel.tubearchivist_video_count || 0}
                    </span>
                </td>
                <td>
                    ${this.getStatusBadge(channel)}
                </td>
                <td>
                    <small class="text-muted">
                        ${this.formatDate(channel.last_updated)}
                    </small>
                </td>
            </tr>
        `).join('');
        
        // Re-attach event listeners for checkboxes
        document.querySelectorAll('.channel-select').forEach(checkbox => {
            checkbox.addEventListener('change', (e) => this.toggleChannelSelection(e.target));
        });
    }
    
    getStatusBadge(channel) {
        const inYouTube = channel.is_in_youtube;
        const inTubeArchivist = channel.is_in_tubearchivist;
        const taInstances = channel.tubearchivist_instances || [];

        const tubeIcons = taInstances.length > 0
            ? taInstances.map(instance => `
                <span class="status-icon tubearchivist-icon"
                      data-service="tubearchivist"
                      data-channel-id="${channel.channel_id}"
                      data-public-url="${this.escapeHtml(instance.public_url || '')}"
                      title="Open in ${this.escapeHtml(instance.name)}">
                    <i class="bi bi-server"></i>
                </span>
            `).join('')
            : `<span class="status-icon tubearchivist-icon" data-service="tubearchivist" data-channel-id="${channel.channel_id}" title="Open in TubeArchivist">
                    <i class="bi bi-server"></i>
               </span>`;

        if (inYouTube && inTubeArchivist) {
            return `
                <div class="status-badge-container">
                    <span class="status-badge status-both">
                        <i class="bi bi-check-circle"></i> Both
                    </span>
                    <div class="status-hover-icons">
                        <span class="status-icon youtube-icon" data-service="youtube" data-channel-id="${channel.channel_id}" title="Open in YouTube">
                            <i class="bi bi-youtube"></i>
                        </span>
                        ${tubeIcons}
                    </div>
                </div>
            `;
        } else if (inYouTube) {
            return `<span class="status-badge status-youtube clickable" data-service="youtube" data-channel-id="${channel.channel_id}" title="Open in YouTube"><i class="bi bi-youtube"></i> YouTube</span>`;
        } else if (inTubeArchivist) {
            return `
                <div class="status-badge-container">
                    <span class="status-badge status-tubearchivist">
                        <i class="bi bi-server"></i> TubeArchivist
                    </span>
                    <div class="status-hover-icons">${tubeIcons}</div>
                </div>
            `;
        } else {
            return '<span class="status-badge status-none"><i class="bi bi-question-circle"></i> Unknown</span>';
        }
    }
    
    async syncYouTube() {
        // Check authentication first
        try {
            const authResponse = await fetch('/api/auth/status');
            const authData = await authResponse.json();
            
            if (!authData.authenticated) {
                await this.showAuthModal();
                return;
            }
        } catch (error) {
            this.showAlert('Error checking authentication: ' + error.message, 'danger');
            return;
        }
        
        await this.performSync('/api/sync/youtube', 'sync-youtube', 'YouTube');
    }
    
    async syncTubeArchivist() {
        await this.performSync('/api/sync/tubearchivist', 'sync-tubearchivist', 'TubeArchivist');
    }
    
    async syncBoth() {
        const syncBtn = document.getElementById('sync-both');
        syncBtn.disabled = true;
        syncBtn.innerHTML = '<span class="spinner-border spinner-border-sm"></span> Syncing...';
        
        try {
            await this.performSync('/api/sync/youtube', 'sync-youtube', 'YouTube', false);
            await this.performSync('/api/sync/tubearchivist', 'sync-tubearchivist', 'TubeArchivist', false);
            
            this.showAlert('Both YouTube and TubeArchivist synced successfully!', 'success');
            await this.loadChannels();
            
        } catch (error) {
            this.showAlert('Error during sync: ' + error.message, 'danger');
        } finally {
            syncBtn.disabled = false;
            syncBtn.innerHTML = '<i class="bi bi-arrow-repeat"></i> Sync Both';
        }
    }
    
    async performSync(endpoint, buttonId, serviceName, showAlert = true) {
        const button = document.getElementById(buttonId);
        const originalHtml = button.innerHTML;
        
        button.disabled = true;
        button.innerHTML = '<span class="spinner-border spinner-border-sm"></span> Syncing...';
        
        try {
            const response = await fetch(endpoint, { method: 'POST' });
            const result = await response.json();
            
            if (response.ok) {
                if (showAlert) {
                    this.showAlert(`${serviceName} synced successfully!`, 'success');
                    await this.loadChannels();
                }
            } else {
                throw new Error(result.error || 'Sync failed');
            }
            
        } catch (error) {
            if (showAlert) {
                this.showAlert(`${serviceName} sync failed: ` + error.message, 'danger');
            }
            throw error;
        } finally {
            button.disabled = false;
            button.innerHTML = originalHtml;
        }
    }
    
    sortBy(field) {
        if (this.currentSort.field === field) {
            this.currentSort.order = this.currentSort.order === 'asc' ? 'desc' : 'asc';
        } else {
            this.currentSort.field = field;
            this.currentSort.order = 'asc';
        }
        
        this.pageOffset = 0; // Reset to first page on sort
        this.loadChannels();
        this.updateSortIndicators();
    }
    
    updateSortIndicators() {
        document.querySelectorAll('.sortable i').forEach(icon => {
            icon.className = 'bi bi-arrow-down-up';
        });
        
        const currentHeader = document.querySelector(`[data-sort="${this.currentSort.field}"] i`);
        if (currentHeader) {
            currentHeader.className = this.currentSort.order === 'asc' ? 'bi bi-arrow-up' : 'bi bi-arrow-down';
        }
    }
    
    toggleChannelSelection(checkbox) {
        const channelId = parseInt(checkbox.value);
        
        if (checkbox.checked) {
            this.selectedChannels.add(channelId);
        } else {
            this.selectedChannels.delete(channelId);
        }
        
        this.updateCounts();
        this.updateSelectAllCheckbox();
        
        // Enable/disable generate list button
        document.getElementById('generate-list').disabled = this.selectedChannels.size === 0;
        document.getElementById('delete-selected').disabled = this.selectedChannels.size === 0;
    }
    
    selectAll(checked) {
        const checkboxes = document.querySelectorAll('.channel-select');
        this.selectedChannels.clear();
        
        checkboxes.forEach(checkbox => {
            checkbox.checked = checked;
            if (checked) {
                this.selectedChannels.add(parseInt(checkbox.value));
            }
        });
        
        this.updateCounts();
        document.getElementById('generate-list').disabled = this.selectedChannels.size === 0;
        document.getElementById('delete-selected').disabled = this.selectedChannels.size === 0;
    }
    
    updateSelectAllCheckbox() {
        const selectAllCheckbox = document.getElementById('select-all');
        const checkboxes = document.querySelectorAll('.channel-select');
        const checkedBoxes = document.querySelectorAll('.channel-select:checked');
        
        if (checkedBoxes.length === 0) {
            selectAllCheckbox.indeterminate = false;
            selectAllCheckbox.checked = false;
        } else if (checkedBoxes.length === checkboxes.length) {
            selectAllCheckbox.indeterminate = false;
            selectAllCheckbox.checked = true;
        } else {
            selectAllCheckbox.indeterminate = true;
        }
    }
    
    updateCounts() {
        document.getElementById('selected-count').textContent = this.selectedChannels.size;
        document.getElementById('total-count').textContent = this.totalChannels;
    }
    
    renderPagination() {
        const pagination = document.getElementById('channels-pagination');
        if (this.channelListMode !== 'paginated') {
            pagination.hidden = true;
            return;
        }

        pagination.hidden = false;
        const start = this.totalChannels === 0 ? 0 : this.pageOffset + 1;
        const end = Math.min(this.pageOffset + this.pageSize, this.totalChannels);
        document.getElementById('page-status').textContent = `${start}-${end} of ${this.totalChannels}`;
        document.getElementById('previous-page').disabled = this.pageOffset === 0;
        document.getElementById('next-page').disabled = end >= this.totalChannels;
    }

    async deleteSelected() {
        if (this.selectedChannels.size === 0) return;
        if (!confirm(`Delete ${this.selectedChannels.size} selected channel(s)?`)) return;

        const ids = Array.from(this.selectedChannels);
        try {
            const responses = await Promise.all(ids.map(id =>
                fetch(`/api/channels/${id}`, { method: 'DELETE' })
            ));
            const failed = responses.filter(response => !response.ok).length;
            if (failed > 0) throw new Error(`Failed to delete ${failed} channel(s)`);

            this.selectedChannels.clear();
            this.showAlert('Selected channels deleted successfully!', 'success');
            await this.loadChannels();
        } catch (error) {
            this.showAlert('Error deleting channels: ' + error.message, 'danger');
        }
    }
    
    async generateList() {
        // Use currently displayed channels if none are selected
        let channelsToUse = [];
        
        if (this.selectedChannels.size > 0) {
            // Use selected channels
            channelsToUse = Array.from(this.selectedChannels);
        } else {
            // Use all currently filtered/displayed channels
            channelsToUse = this.channels.map(ch => ch.channel_id);
        }
        
        if (channelsToUse.length === 0) {
            this.showAlert('No channels available to generate list', 'warning');
            return;
        }
        
        try {
            const response = await fetch('/api/generate-list', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ channel_ids: channelsToUse })
            });
            
            const result = await response.json();
            
            if (response.ok) {
                document.getElementById('generated-list').value = result.formatted_list;
                new bootstrap.Modal(document.getElementById('generateListModal')).show();
            } else {
                throw new Error(result.error || 'Failed to generate list');
            }
            
        } catch (error) {
            this.showAlert('Error generating list: ' + error.message, 'danger');
        }
    }
    
    async copyToClipboard() {
        const textArea = document.getElementById('generated-list');
        
        try {
            await navigator.clipboard.writeText(textArea.value);
            this.showAlert('List copied to clipboard!', 'success');
        } catch (error) {
            // Fallback for older browsers
            textArea.select();
            document.execCommand('copy');
            this.showAlert('List copied to clipboard!', 'success');
        }
    }
    

    
    showAlert(message, type = 'info') {
        const statusDiv = document.getElementById('sync-status');
        const alertId = 'alert-' + Date.now();
        
        const alertHtml = `
            <div id="${alertId}" class="alert alert-${type} alert-dismissible fade show" role="alert">
                ${this.escapeHtml(message)}
                <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
            </div>
        `;
        
        statusDiv.insertAdjacentHTML('beforeend', alertHtml);
        
        // Auto-remove after 5 seconds
        setTimeout(() => {
            const alert = document.getElementById(alertId);
            if (alert) {
                const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
                bsAlert.close();
            }
        }, 5000);
    }
    
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
    
    formatDate(dateString) {
        if (!dateString) return 'Never';
        
        const date = new Date(dateString);
        return date.toLocaleDateString() + ' ' + date.toLocaleTimeString([], { 
            hour: '2-digit', 
            minute: '2-digit' 
        });
    }
}

// Initialize the app when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new ChannelComparisonApp();
});