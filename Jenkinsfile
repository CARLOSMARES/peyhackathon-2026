pipeline {
    agent any

    options {
        disableConcurrentBuilds()
        timestamps()
    }

    stages {
        stage('Install') {
            steps {
                sh 'corepack enable'
                sh 'pnpm install --frozen-lockfile'
                sh 'pnpm backend:install'
            }
        }

        stage('Test') {
            steps {
                sh 'pnpm test'
            }
        }

        stage('Build') {
            steps {
                sh 'pnpm build'
                sh 'docker compose build'
            }
        }

        stage('Deploy') {
            when {
                branch 'main'
            }
            steps {
                sshagent(credentials: ['monorepo-deploy-key']) {
                    sh '''
                      ssh -o StrictHostKeyChecking=yes "$DEPLOY_USER@$DEPLOY_HOST" \
                        "cd '$DEPLOY_PATH' && git pull --ff-only && pnpm docker:up"
                    '''
                }
            }
        }
    }
}
