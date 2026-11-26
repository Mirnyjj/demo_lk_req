pipeline {
    agent { label 'linux-docker' }
    options { timestamps(); disableConcurrentBuilds() }
    environment {
        OPENSPEC_TELEMETRY = '0'
        COMPOSE_PROJECT_NAME = "heat-dispatcher-ci-${BUILD_NUMBER}"
        IMAGE_TAG = "${GIT_COMMIT}"
        E2E_BASE_URL = 'http://127.0.0.1:8080'
    }
    stages {
        stage('Prepare') {
            steps {
                sh 'python3 tools/bootstrap.py'
                sh 'uv sync --project backend --frozen'
                sh 'npm ci --prefix frontend --no-audit --no-fund'
                sh 'docker compose up -d --wait postgres redis'
            }
        }
        stage('Checks') {
            steps { sh 'python3 tools/quality.py check' }
        }
        stage('Contracts') {
            steps {
                dir('backend') {
                    sh 'uv audit --frozen --no-dev'
                    sh 'uv run --frozen --env-file ../.env python manage.py spectacular --validate --fail-on-warn'
                }
                sh 'npm audit --prefix frontend --omit=dev'
                sh 'npx --yes @fission-ai/openspec@2.2.0 validate --all --strict'
            }
        }
        stage('Images') {
            steps { sh 'docker compose --profile app build web nginx' }
        }
        stage('Local staging') {
            steps {
                sh 'docker compose --profile app up -d --wait --wait-timeout 180 web worker beat nginx'
                sh 'docker compose --profile app run --rm --no-deps web python manage.py seed_demo'
                sh 'python3 tools/smoke.py --base-url "$E2E_BASE_URL"'
            }
        }
        stage('Browser scenarios') {
            steps {
                dir('tools/e2e') {
                    sh 'npm ci --no-audit --no-fund'
                    sh 'npx playwright install --with-deps chromium'
                    sh 'npm test'
                }
            }
        }
    }
    post {
        failure {
            sh 'docker compose --profile app logs --no-color --tail 100 web worker beat'
        }
        always {
            archiveArtifacts artifacts: 'tools/e2e/test-results/**/*', allowEmptyArchive: true
            sh 'docker compose --profile app down --remove-orphans'
        }
    }
}
