plugins {
    id("com.android.application")
}

android {
    namespace = "com.warsh.murajaa"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.warsh.murajaa"
        minSdk = 26
        targetSdk = 34
        versionCode = (System.getenv("GITHUB_RUN_NUMBER") ?: "1").toInt()
        versionName = "0.1"
    }

    // One fixed key, so a newer build installs over the older one without uninstalling.
    signingConfigs {
        create("murajaa") {
            storeFile = file("murajaa.keystore")
            storePassword = "murajaa123"
            keyAlias = "murajaa"
            keyPassword = "murajaa123"
        }
    }

    buildTypes {
        debug {
            signingConfig = signingConfigs.getByName("murajaa")
        }
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("murajaa")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    lint {
        checkReleaseBuilds = false
        abortOnError = false
    }
}
