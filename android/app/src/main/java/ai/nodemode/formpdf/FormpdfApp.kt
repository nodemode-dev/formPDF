package ai.nodemode.formpdf

import android.app.Application

class FormpdfApp : Application() {
    val engine: Engine by lazy { Engine(this) }
}
