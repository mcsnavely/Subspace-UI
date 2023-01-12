pipeline {
  agent any

  environment {
    QT_QPA_PLATFORM="offscreen"
  }

  stages {
    stage('Test') {
      steps {
        echo "Testing..."
        sh 'pip3 install pyqt5'
        sh 'pip3 install cryptography'
        sh 'pip3 install pycryptodome'
        sh 'pip3 install pytest'
        sh 'pip3 install pytest-mock'
        sh 'pip3 install pytest_qt'
        sh 'pip3 install buffer'
        sh 'pip3 install pipreqs'
        sh 'sudo python3 -m pytest ./tests'
      }
    }
  }
}

