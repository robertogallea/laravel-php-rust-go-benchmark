# php-fpm-tuned: the php-fpm-deployed image plus configuration. No application file changes.
ARG BASE
FROM ${BASE}

USER root

# Opcache/JIT settings, FPM pool template, nginx config, start script, inspection script.
COPY php-tuned.ini /usr/local/etc/php/conf.d/zz-tuned.ini
COPY php-fpm.conf.template /usr/local/etc/php-fpm-tuned.conf.template
COPY nginx.conf /etc/nginx/nginx.conf
COPY default.conf.template /etc/nginx/http.d/default.conf.template
COPY start-container /usr/local/bin/start-container
COPY status.php /opt/bench/status.php

# The start script renders the pool file as www-data (the image runs unprivileged).
RUN chmod +x /usr/local/bin/start-container \
    && touch /usr/local/etc/php-fpm.d/zz-tuned.conf \
    && chown www-data:www-data /usr/local/etc/php-fpm.d/zz-tuned.conf

# Autoloader: the deployed image's classmap was generated before the app was copied in, so App\ classes
# resolve through PSR-4 lookups. Rebuild it with the app present and make it authoritative (no filesystem
# fallbacks). composer is mounted for this one step and is not left in the image.
RUN --mount=from=composer:2.8,source=/usr/bin/composer,target=/usr/bin/composer \
    cd /app && composer dump-autoload --no-dev --no-scripts --classmap-authoritative --no-interaction

# Environment-independent Laravel caches, built at image time. config:cache runs at container start.
RUN cd /app \
    && export APP_ENV=production APP_KEY=base64:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA= \
              DB_CONNECTION=sqlite DB_DATABASE=/app/database/database.sqlite \
    && php artisan route:cache && php artisan event:cache && php artisan view:cache \
    && chown -R www-data:www-data bootstrap/cache storage/framework/views

USER www-data
CMD ["start-container"]
