# syntax=docker/dockerfile:1
# Build overlay: the PHP showcase (same exported revision, build context = build/php-showcase)
# served by Laravel Octane on FrankenPHP. The showcase repo itself is never modified; everything
# that differs from its own Dockerfile is in this file and the files next to it (see overlays/php-octane/README.md).

FROM composer:2.8 AS vendor

WORKDIR /app

COPY composer.json composer.lock ./
# CHANGE 1: add laravel/octane at a pinned version. 2.23.0 is the newest release that accepts the locked laravel/framework 13.25.0 (2.24+ need >=13.30). ext-sockets is a platform requirement of a dev package (pest-plugin-browser) and is ignored.
RUN --mount=type=secret,id=composer_auth,dst=/run/secrets/composer_auth \
    COMPOSER_AUTH="$(cat /run/secrets/composer_auth)" \
    composer require laravel/octane:2.23.0 --update-no-dev --ignore-platform-req=ext-sockets --no-interaction --no-progress --no-scripts --optimize-autoloader


FROM node:22-alpine AS assets

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY --from=vendor /app/vendor ./vendor
COPY vite.config.js ./
COPY resources ./resources
COPY public ./public
RUN npm run build


# CHANGE 2: official FrankenPHP image, PHP 8.4 (ZTS), pinned by digest (tag 1-php8.4-alpine, FrankenPHP v1.14.0, PHP 8.4.28).
FROM dunglas/frankenphp@sha256:f81693fa548684eb12964eeab78d86325b75c5cd91289c09ffc4dd4404a641e5 AS runtime

WORKDIR /app

# Same extensions as the FPM image (pdo_sqlite and dom are already present), plus pcntl: `octane:start` needs it for signal handling.
RUN install-php-extensions zip pdo_sqlite dom pcntl

COPY --from=vendor /app/vendor ./vendor
COPY . .
# CHANGE 3: the vendor stage ran composer require, so the manifest and lock that ship are the updated ones.
COPY --from=vendor /app/composer.json /app/composer.lock ./
COPY --from=assets /app/public/build ./public/build
# CHANGE 4: opcache/JIT settings and the entrypoint come from the overlay context.
COPY --from=overlay php-opcache.ini $PHP_INI_DIR/conf.d/zz-bench-opcache.ini
COPY --from=overlay start-octane /usr/local/bin/start-octane
# ANPR's WAF rejects Render's network, so import the copies the weekly
# workflow mirrors to the anpr-sources release. Identical to the showcase Dockerfile.
ADD https://github.com/robertogallea/laravel-codicefiscale-showcase/releases/download/anpr-sources/ANPR_archivio_comuni.csv \
    https://github.com/robertogallea/laravel-codicefiscale-showcase/releases/download/anpr-sources/ISTAT_comuni_soppressi.json \
    https://github.com/robertogallea/laravel-codicefiscale-showcase/releases/download/anpr-sources/tabella_2_statiesteri.xlsx \
    https://github.com/robertogallea/laravel-codicefiscale-showcase/releases/download/anpr-sources/ISTAT_storico_paesi_esteri.json \
    /tmp/anpr/

# Data preparation is identical to the showcase Dockerfile (migrate, seed, import places).
# CHANGE 5: octane:install --server=frankenphp (publishes config/octane.php).
RUN chmod +x /usr/local/bin/start-octane \
    && mkdir -p storage/app/codicefiscale storage/framework/cache/data storage/framework/sessions storage/framework/views storage/logs bootstrap/cache \
    && touch database/database.sqlite \
    && export APP_ENV=production APP_KEY=base64:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA= DB_CONNECTION=sqlite DB_DATABASE=/app/database/database.sqlite \
    && php artisan package:discover --ansi \
    && php artisan octane:install --server=frankenphp --no-interaction \
    && php artisan migrate --force \
    && php artisan db:seed --class=Database\\Seeders\\ProductionDemoSeeder --force \
    && php artisan codice-fiscale:import-places /tmp/anpr/ANPR_archivio_comuni.csv /tmp/anpr/ISTAT_comuni_soppressi.json /tmp/anpr/tabella_2_statiesteri.xlsx /tmp/anpr/ISTAT_storico_paesi_esteri.json \
    && rm -rf /tmp/anpr \
    && chown -R www-data:www-data bootstrap/cache database storage

ENV APP_ENV=production \
    APP_DEBUG=false \
    DB_CONNECTION=sqlite \
    DB_DATABASE=/app/database/database.sqlite \
    LOG_CHANNEL=stderr \
    OCTANE_SERVER=frankenphp \
    XDG_CONFIG_HOME=/tmp/caddy-config \
    XDG_DATA_HOME=/tmp/caddy-data \
    PORT=10000

USER www-data

EXPOSE 10000

CMD ["start-octane"]
