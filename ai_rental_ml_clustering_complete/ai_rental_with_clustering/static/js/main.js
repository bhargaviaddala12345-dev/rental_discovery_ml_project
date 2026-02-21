// AI Rental Discovery with ML Clustering - JavaScript
document.addEventListener('DOMContentLoaded', function() {
    console.log('🤖 AI Rental Discovery with ML Clustering loaded');

    initFlashMessages();
    initGeolocation();
    initFormValidation();

    // Geolocation functionality
    function initGeolocation() {
        const locationBtn = document.getElementById('locationBtn');

        if (locationBtn) {
            locationBtn.addEventListener('click', function(e) {
                e.preventDefault();
                getUserLocation();
            });
        }

        function getUserLocation() {
            const btn = document.getElementById('locationBtn');
            const status = document.getElementById('locationStatus');
            const cityInput = document.getElementById('city');

            if (!navigator.geolocation) {
                showLocationError('Geolocation not supported');
                return;
            }

            btn.innerHTML = '<span class="loading"></span>Getting Location...';
            btn.disabled = true;

            if (status) {
                status.innerHTML = '<div class="geo-status">📍 Detecting location...</div>';
            }

            const options = {
                enableHighAccuracy: true,
                timeout: 10000,
                maximumAge: 300000
            };

            navigator.geolocation.getCurrentPosition(
                function(position) {
                    const latitude = position.coords.latitude;
                    const longitude = position.coords.longitude;

                    fetch('/api/location-search', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                        },
                        body: JSON.stringify({
                            latitude: latitude,
                            longitude: longitude
                        })
                    })
                    .then(response => response.json())
                    .then(data => {
                        if (data.success) {
                            if (cityInput) {
                                cityInput.value = data.city;
                                showLocationSuccess(`Location found: ${data.city}`);
                            }

                            setTimeout(() => {
                                const searchForm = document.querySelector('form[action*="search"]');
                                if (searchForm) {
                                    const locationInput = document.createElement('input');
                                    locationInput.type = 'hidden';
                                    locationInput.name = 'location_search';
                                    locationInput.value = data.city;
                                    searchForm.appendChild(locationInput);

                                    searchForm.submit();
                                }
                            }, 1500);

                        } else {
                            showLocationError(data.error || 'Could not determine city');
                        }
                    })
                    .catch(error => {
                        console.error('Location error:', error);
                        showLocationError('Failed to process location');
                    })
                    .finally(() => {
                        resetLocationButton();
                    });
                },
                function(error) {
                    let message = '';

                    switch(error.code) {
                        case error.PERMISSION_DENIED:
                            message = 'Location access denied';
                            break;
                        case error.POSITION_UNAVAILABLE:
                            message = 'Location unavailable';
                            break;
                        case error.TIMEOUT:
                            message = 'Location request timed out';
                            break;
                        default:
                            message = 'Unknown error occurred';
                            break;
                    }

                    showLocationError(message);
                    resetLocationButton();
                },
                options
            );
        }

        function showLocationSuccess(message) {
            const status = document.getElementById('locationStatus');
            if (status) {
                status.innerHTML = `<div class="geo-status geo-success">✅ ${message}</div>`;
                setTimeout(() => {
                    if (status.innerHTML.includes(message)) {
                        status.innerHTML = '';
                    }
                }, 5000);
            }
        }

        function showLocationError(message) {
            const status = document.getElementById('locationStatus');
            if (status) {
                status.innerHTML = `<div class="geo-status geo-error">❌ ${message}</div>`;
                setTimeout(() => {
                    if (status.innerHTML.includes(message)) {
                        status.innerHTML = '';
                    }
                }, 8000);
            }
        }

        function resetLocationButton() {
            const btn = document.getElementById('locationBtn');
            if (btn) {
                btn.innerHTML = '📍 Use My Location';
                btn.disabled = false;
            }
        }
    }

    // Flash messages
    function initFlashMessages() {
        const alerts = document.querySelectorAll('.alert');
        alerts.forEach((alert, index) => {
            const closeBtn = document.createElement('span');
            closeBtn.innerHTML = '×';
            closeBtn.style.cssText = `
                position: absolute;
                top: 12px;
                right: 18px;
                font-size: 28px;
                cursor: pointer;
                color: rgba(255,255,255,0.8);
                font-weight: bold;
            `;
            closeBtn.addEventListener('click', function() {
                alert.style.opacity = '0';
                alert.style.transform = 'translateX(100%)';
                setTimeout(() => alert.remove(), 300);
            });
            alert.style.position = 'relative';
            alert.appendChild(closeBtn);

            setTimeout(() => {
                if (alert.parentNode) {
                    alert.style.opacity = '0';
                    setTimeout(() => alert.remove(), 300);
                }
            }, 7000 + (index * 500));
        });
    }

    // Form validation
    function initFormValidation() {
        const forms = document.querySelectorAll('form');
        forms.forEach(form => {
            form.addEventListener('submit', function(e) {
                const submitBtn = this.querySelector('button[type="submit"]:not([id="locationBtn"])');
                if (submitBtn && !submitBtn.disabled) {
                    const originalText = submitBtn.innerHTML;
                    submitBtn.innerHTML = '<span class="loading"></span>Processing...';
                    submitBtn.disabled = true;

                    setTimeout(() => {
                        if (submitBtn.disabled) {
                            submitBtn.innerHTML = originalText;
                            submitBtn.disabled = false;
                        }
                    }, 15000);
                }
            });
        });
    }
});

// Global filter function
window.filterByAC = function(city, acType) {
    const form = document.createElement('form');
    form.method = 'POST';
    form.action = '/filter_ac';
    form.style.display = 'none';

    const cityInput = document.createElement('input');
    cityInput.type = 'hidden';
    cityInput.name = 'city';
    cityInput.value = city;
    form.appendChild(cityInput);

    const acInput = document.createElement('input');
    acInput.type = 'hidden';
    acInput.name = 'ac_type';
    acInput.value = acType;
    form.appendChild(acInput);

    document.body.appendChild(form);
    form.submit();
};

console.log('✅ AI Rental with ML Clustering initialized');
