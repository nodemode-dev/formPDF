package ai.nodemode.formpdf

import android.content.Context
import android.graphics.pdf.PdfRenderer
import android.net.Uri
import android.os.Bundle
import android.os.CancellationSignal
import android.os.ParcelFileDescriptor
import android.print.PageRange
import android.print.PrintAttributes
import android.print.PrintDocumentAdapter
import android.print.PrintDocumentInfo
import android.provider.OpenableColumns
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream

object Files {
    private const val NAME_MAX = 120
    private const val BYTES_MAX = 235
    private val unsafe = Regex("[^\\p{L}\\p{M}\\p{N} ._()-]")
    private val reserved = Regex("(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]) *(\\..*)?")

    fun home(context: Context): File = File(context.filesDir, "Formpdf").canonicalFile

    fun inside(context: Context, path: String): File? {
        val file = runCatching { File(path).canonicalFile }.getOrNull() ?: return null
        val root = home(context)
        return file.takeIf { it.isFile && it.path.startsWith(root.path + File.separator) }
    }

    fun displayName(context: Context, uri: Uri): String? = runCatching {
        context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { cursor ->
            if (cursor.moveToFirst()) cursor.getString(0) else null
        }
    }.getOrNull() ?: uri.lastPathSegment?.substringAfterLast('/')

    private fun fit(name: String): String {
        val dot = name.lastIndexOf('.')
        val tail = if (dot >= 0 && name.length - dot <= 9) name.substring(dot) else ""
        var stem = name.dropLast(tail.length).take(NAME_MAX - tail.length)
        while (stem.isNotEmpty() && (stem.last().isHighSurrogate() || (stem + tail).toByteArray().size > BYTES_MAX)) stem = stem.dropLast(1)
        val kept = (stem + tail).trim('.', ' ')
        return if (reserved.matches(kept)) "_$kept" else kept
    }

    fun bringIn(context: Context, uri: Uri): File? = runCatching {
        val given = displayName(context, uri)?.let { fit(unsafe.replace(it, "_").trim('.', ' ')) }.orEmpty()
        val stem = given.ifEmpty { "Document.pdf" }
        val name = if (stem.lowercase().endsWith(".pdf")) stem else "$stem.pdf"
        val inbox = File(home(context), "Inbox").apply { mkdirs() }
        var target = File(inbox, name)
        var n = 2
        while (target.exists()) target = File(inbox, "${name.removeSuffix(".pdf")} ($n).pdf").also { n++ }
        context.contentResolver.openInputStream(uri)?.use { input -> FileOutputStream(target).use { input.copyTo(it) } }
            ?: return null
        target
    }.getOrNull()

    fun copyOut(context: Context, file: File, uri: Uri): Boolean = runCatching {
        context.contentResolver.openOutputStream(uri, "wt")?.use { out -> FileInputStream(file).use { it.copyTo(out) } } != null
    }.getOrDefault(false)
}

class PdfPrintAdapter(private val file: File, private val name: String) : PrintDocumentAdapter() {
    private val pages: Int by lazy {
        runCatching {
            ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY).use { fd -> PdfRenderer(fd).use { it.pageCount } }
        }.getOrDefault(PrintDocumentInfo.PAGE_COUNT_UNKNOWN)
    }

    override fun onLayout(old: PrintAttributes?, new: PrintAttributes?, cancel: CancellationSignal?, callback: LayoutResultCallback, extras: Bundle?) {
        if (cancel?.isCanceled == true) {
            callback.onLayoutCancelled()
            return
        }
        val info = PrintDocumentInfo.Builder(name)
            .setContentType(PrintDocumentInfo.CONTENT_TYPE_DOCUMENT)
            .setPageCount(if (pages > 0) pages else PrintDocumentInfo.PAGE_COUNT_UNKNOWN)
            .build()
        callback.onLayoutFinished(info, old != new)
    }

    override fun onWrite(pages: Array<out PageRange>?, destination: ParcelFileDescriptor, cancel: CancellationSignal?, callback: WriteResultCallback) {
        val written = runCatching {
            FileInputStream(file).use { input -> FileOutputStream(destination.fileDescriptor).use { input.copyTo(it) } }
        }
        when {
            cancel?.isCanceled == true -> callback.onWriteCancelled()
            written.isSuccess -> callback.onWriteFinished(arrayOf(PageRange.ALL_PAGES))
            else -> callback.onWriteFailed(written.exceptionOrNull()?.message)
        }
    }
}
