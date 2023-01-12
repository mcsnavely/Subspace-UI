pipeline {
  agent any

  stages {
    stage('Test') {
      steps {
        echo "Testing..."
        sh 'pip3 install pyqt5'
        sh 'pip3 install cryptography'
        sh 'pip3 install pycryptodome'
        sh 'pip3 install pytest'
        sh 'pip3 install pytest-mock'
        sh 'pip3 install pytest-qt'
        sh 'pip3 install buffer'
        sh 'pip3 install pipreqs'
        sh 'python3 -m pytest ${WORKSPACE}/tests'
      }
    }
  }
}

