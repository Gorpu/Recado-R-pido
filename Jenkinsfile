pipeline {
    // O agente precisa de Git, Bash, Python 3.11+ com venv e binutils.
    agent { label 'linux-debian' }

    options {
        skipDefaultCheckout()
        timeout(time: 30, unit: 'MINUTES')
    }

    stages {
        stage('Checkout') {
            steps {
                deleteDir()
                checkout scm
            }
        }

        stage('Dependências') {
            steps {
                sh '''
                    python3 -m venv .venv-linux
                    .venv-linux/bin/python -m pip install -r requirements.txt 'pyinstaller>=6,<7'
                '''
            }
        }

        stage('Testes') {
            steps {
                sh '.venv-linux/bin/python -m unittest discover -s tests'
            }
        }

        stage('Build Linux') {
            steps {
                sh 'bash build-linux.sh'
                archiveArtifacts artifacts: 'output/RecadoRapido-Linux/RecadoRapido', fingerprint: true
            }
        }
    }

    post {
        cleanup {
            deleteDir()
        }
    }
}
