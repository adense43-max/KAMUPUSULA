package tr.com.kamupusula

import android.os.Bundle
import android.content.Intent
import android.net.Uri
import android.text.Html
import android.app.Activity
import android.app.AlarmManager
import android.app.DatePickerDialog
import android.app.TimePickerDialog
import android.app.PendingIntent
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.pm.PackageManager
import android.Manifest
import android.os.Build
import android.widget.Toast
import android.speech.tts.TextToSpeech
import java.util.Locale
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import java.util.Calendar
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.background
import androidx.compose.ui.draw.clip
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.activity.compose.BackHandler
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.Worker
import androidx.work.WorkerParameters
import java.util.concurrent.TimeUnit
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Brush
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Favorite
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Tune
import androidx.compose.material.icons.filled.CalendarToday
import androidx.compose.material.icons.filled.LocationOn
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.ArrowForward
import androidx.compose.material.icons.filled.Work
import androidx.compose.material.icons.filled.School
import androidx.compose.material.icons.filled.Description
import androidx.compose.material.icons.filled.Star
import androidx.compose.material.icons.filled.AccessTime
import androidx.compose.material.icons.filled.Group
import androidx.compose.material.icons.filled.Business
import androidx.compose.material.icons.filled.Place
import androidx.compose.material.icons.filled.MenuBook
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.filled.FilterList
import androidx.compose.material.icons.filled.Event
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Explore
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material.icons.filled.Assignment
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.viewinterop.AndroidView
import com.google.android.gms.ads.AdListener
import com.google.android.gms.ads.AdLoader
import com.google.android.gms.ads.AdRequest
import com.google.android.gms.ads.AdSize
import com.google.android.gms.ads.LoadAdError
import com.google.android.gms.ads.MobileAds
import com.google.android.gms.ads.nativead.NativeAd
import com.google.android.gms.ads.nativead.NativeAdView
import android.widget.LinearLayout
import android.widget.TextView
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.net.CookieHandler
import java.net.CookieManager
import java.net.CookiePolicy
import java.net.URI
import java.time.LocalDate
import java.time.temporal.ChronoUnit

private data class OfficialSourceLink(val url: String, val name: String)
private data class JobListing(
    val id: Int, val institution: String, val title: String, val description: String, val aiReadableContent: String?,
    val deadline: String?, val announcementStartDate: String?, val applicationStartDate: String?, val applicationEndDate: String?,
    val positions: List<String>, val sourceUrl: String, val officialSourceLinks: List<OfficialSourceLink>, val lastCheckedAt: String,
    val recruitmentType: String?, val vacancyCount: Int?, val applicationMethod: String?, val pdfUrl: String?,
    val city: String?, val institutionType: String?,
    val allowedEducation: List<String>, val allowedDepartments: List<String>, val allowedKpssTypes: List<String>, val minKpssScore: Double?,
    val ageMin: Int?, val ageMax: Int?, val ageAsOf: String?, val scoreRequirement: String?, val examType: String?, val applicationPlace: String?, val positionDetails: List<String>
)
private data class ListingFlag(val icon: String, val label: String)
private data class GuideContent(val id: Int, val type: String, val title: String, val body: String)
// Rehber içerikleri yönetici panelindeki aktif /content kayıtlarından yüklenir.

private val BANNER_AD_UNIT_ID get() = BuildConfig.BANNER_AD_UNIT_ID
private val NATIVE_AD_UNIT_ID get() = BuildConfig.NATIVE_AD_UNIT_ID

@Composable
private fun AdMobBanner() {
    AndroidView(
        modifier = Modifier.fillMaxWidth().height(60.dp),
        factory = { ctx ->
            com.google.android.gms.ads.AdView(ctx).apply {
                adUnitId = BANNER_AD_UNIT_ID
                setAdSize(AdSize.getCurrentOrientationAnchoredAdaptiveBannerAdSize(
                    ctx, (ctx.resources.displayMetrics.widthPixels / ctx.resources.displayMetrics.density).toInt()
                ))
                loadAd(AdRequest.Builder().build())
            }
        }
    )
}

@Composable
private fun NativeAdCard() {
    val context = LocalContext.current
    if (NATIVE_AD_UNIT_ID.isBlank()) return
    var loadedAd by remember { mutableStateOf<NativeAd?>(null) }
    DisposableEffect(context) {
        val loader = AdLoader.Builder(context, NATIVE_AD_UNIT_ID)
            .forNativeAd { ad ->
                loadedAd?.destroy()
                loadedAd = ad
            }
            .withAdListener(object : AdListener() {
                override fun onAdFailedToLoad(error: LoadAdError) {
                    loadedAd = null
                }
            })
            .build()
        loader.loadAd(AdRequest.Builder().build())
        onDispose {
            loadedAd?.destroy()
            loadedAd = null
        }
    }
    val ad = loadedAd
    if (ad != null) {
        Card(
            modifier = Modifier.fillMaxWidth().padding(vertical = 9.dp),
            shape = RoundedCornerShape(17.dp),
            colors = CardDefaults.cardColors(containerColor = Color.White),
            elevation = CardDefaults.cardElevation(1.dp)
        ) {
            AndroidView(
                modifier = Modifier.fillMaxWidth().padding(14.dp),
                factory = { ctx -> createKamuPusulaNativeAdView(ctx) },
                update = { view ->
                    val nativeView = view as NativeAdView
                    (nativeView.headlineView as TextView).text = ad.headline
                    (nativeView.bodyView as TextView).apply {
                        text = ad.body.orEmpty()
                        visibility = if (ad.body.isNullOrBlank()) android.view.View.GONE else android.view.View.VISIBLE
                    }
                    (nativeView.callToActionView as android.widget.Button).apply {
                        text = ad.callToAction ?: "İncele"
                        visibility = if (ad.callToAction.isNullOrBlank()) android.view.View.GONE else android.view.View.VISIBLE
                    }
                    nativeView.setNativeAd(ad)
                }
            )
        }
    }
}

private fun createKamuPusulaNativeAdView(context: Context): NativeAdView {
    val adView = NativeAdView(context)
    val content = LinearLayout(context).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(2, 2, 2, 2)
    }
    val label = TextView(context).apply {
        text = "REKLAM"
        textSize = 10f
        setTextColor(android.graphics.Color.rgb(90, 105, 125))
    }
    val headline = TextView(context).apply {
        textSize = 16f
        setTypeface(typeface, android.graphics.Typeface.BOLD)
        setTextColor(android.graphics.Color.rgb(23, 26, 46))
        setPadding(0, 6, 0, 5)
    }
    val body = TextView(context).apply {
        textSize = 13f
        setTextColor(android.graphics.Color.rgb(85, 98, 118))
        setPadding(0, 0, 0, 8)
    }
    val cta = android.widget.Button(context).apply { isAllCaps = false }
    content.addView(label)
    content.addView(headline)
    content.addView(body)
    content.addView(cta)
    adView.addView(content, android.widget.FrameLayout.LayoutParams(
        android.widget.FrameLayout.LayoutParams.MATCH_PARENT,
        android.widget.FrameLayout.LayoutParams.WRAP_CONTENT
    ))
    adView.headlineView = headline
    adView.bodyView = body
    adView.callToActionView = cta
    return adView
}

@Composable
private fun ListingFeedWithAds(
    items: List<JobListing>,
    city: String,
    education: String,
    department: String,
    kpssType: String,
    kpssScore: String,
    onSelect: (JobListing) -> Unit
) {
    items.forEachIndexed { index, item ->
        ListingPreviewCard(item, city, education, department, kpssType, kpssScore) { onSelect(item) }
        if ((index + 1) % 6 == 0) NativeAdCard()
    }
}

private fun normalizeKpssType(value: String): String =
    value.uppercase().replace(Regex("""(?i)KPSS"""), "").replace(Regex("""[^A-Z0-9]"""), "")

private fun explicitKpssTypes(item: JobListing): Set<String> {
    val fromFields = item.allowedKpssTypes.map(::normalizeKpssType).filter { it.isNotBlank() }.toSet()
    val fromText = Regex("""(?i)KPSS\s*(P\d{1,3})""").findAll(item.description + " " + (item.scoreRequirement ?: ""))
        .map { normalizeKpssType(it.groupValues[1]) }.toSet()
    return fromFields + fromText
}

private fun explicitMinimumKpss(item: JobListing, kpssType: String = ""): Double? {
    val texts = listOfNotNull(item.scoreRequirement, item.description)
        .map { it.replace(Regex("""\s+"""), " ").trim() }
    val type = normalizeKpssType(kpssType)
    val typeSpecificPatterns = if (type.isNotBlank()) listOf(
        Regex("""(?i)KPSS\s*\${type}[^.!?;]{0,180}?(?:en\s+az|asgari|minimum)\s*[:：]?\s*(\d{2,3}(?:[.,]\d+)?)"""),
        Regex("""(?i)(?:en\s+az|asgari|minimum)\s*[:：]?\s*(\d{2,3}(?:[.,]\d+)?)[^.!?;]{0,180}?KPSS\s*\${type}""")
    ) else emptyList()
    val generalPatterns = listOf(
        Regex("""(?i)KPSS\s*P\d{1,3}[^.!?;]{0,180}?(?:en\s+az|asgari|minimum)\s*[:：]?\s*(\d{2,3}(?:[.,]\d+)?)"""),
        Regex("""(?i)(?:en\s+az|asgari|minimum)\s*[:：]?\s*(\d{2,3}(?:[.,]\d+)?)[^.!?;]{0,180}?KPSS\s*P\d{1,3}""")
    )
    for (text in texts) for (pattern in typeSpecificPatterns + generalPatterns) {
        val value = pattern.find(text)?.groupValues?.getOrNull(1)?.replace(',', '.')?.toDoubleOrNull()
        if (value != null && value in 0.0..100.0) return value
    }
    return item.minKpssScore?.takeIf { it in 0.0..100.0 }
}

private fun profileCompatible(
    item: JobListing, city: String, education: String, department: String,
    kpssType: String, kpssScore: String
): Boolean {
    // Bilgi ilanda açıkça yazmıyorsa kullanıcıyı otomatik eleme; yalnızca açık çelişkileri ele.
    if (city.isNotBlank() && !item.city.isNullOrBlank() && !item.city.contains(city, true)) return false
    if (education.isNotBlank() && item.allowedEducation.isNotEmpty() &&
        item.allowedEducation.none { it.equals(education, true) }) return false
    if (department.isNotBlank() && item.allowedDepartments.isNotEmpty() &&
        item.allowedDepartments.none { it.equals(department, true) }) return false
    val declaredTypes = explicitKpssTypes(item)
    if (kpssType.isNotBlank() && declaredTypes.isNotEmpty() &&
        normalizeKpssType(kpssType) !in declaredTypes) return false
    val score = Regex("""\d{1,3}(?:[.,]\d+)?""").find(kpssScore)?.value
        ?.replace(',', '.')?.toDoubleOrNull()
    val minimum = explicitMinimumKpss(item, kpssType)
    if (score != null && minimum != null && score < minimum) return false
    return true
}

private fun listingFlags(title: String): List<ListingFlag> {
    val normalized = title.lowercase()
    return buildList {
        if (listOf("engelli", "özürlü").any { it in normalized }) {
            add(ListingFlag("♿", "Engelli"))
        }
        if (listOf("eski hükümlü", "eski hükümluler", "eski hükümlüler").any { it in normalized }) {
            add(ListingFlag("⚖️", "Eski hükümlü"))
        }
    }
}

private data class EligibilityResult(val status: String, val reasons: List<String>, val missing: List<String>, val disclaimer: String)
private sealed interface ListingState {
    data object Loading : ListingState
    data class Loaded(val listings: List<JobListing>, val sourceMessage: String? = null) : ListingState
    data class Failed(val message: String) : ListingState
    data object NotConfigured : ListingState
}
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        MobileAds.initialize(this) {}
        setContent { KamuPusulaApp() }
        val constraints = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()
        val request = PeriodicWorkRequestBuilder<NewListingsWorker>(15, TimeUnit.MINUTES)
            .setConstraints(constraints).build()
        WorkManager.getInstance(this).enqueueUniquePeriodicWork(
            "kamupusula_new_listing_check", ExistingPeriodicWorkPolicy.KEEP, request
        )
    }
}

class NewListingsWorker(context: Context, params: WorkerParameters) : Worker(context, params) {
    override fun doWork(): Result {
        val prefs = applicationContext.getSharedPreferences("kamupusula_local", Context.MODE_PRIVATE)
        var connection: HttpURLConnection? = null
        return try {
            if (prefs.getBoolean("new_listing_notifications", false)) {
                val base = BuildConfig.API_BASE_URL.trim().trimEnd('/')
                connection = (URL("$base/listings").openConnection() as HttpURLConnection).apply {
                    requestMethod = "GET"; connectTimeout = 10000; readTimeout = 20000
                    setRequestProperty("Accept", "application/json")
                }
                if (connection.responseCode !in 200..299) return Result.retry()
                val array = JSONArray(connection.inputStream.bufferedReader().use { it.readText() })
                val currentIds = buildSet { for (i in 0 until array.length()) add(array.getJSONObject(i).optInt("id").toString()) }
                val previousIds = prefs.getStringSet("known_listing_ids", emptySet())?.toSet().orEmpty()
                val newIds = if (previousIds.isEmpty()) emptySet() else currentIds - previousIds
                val keywords = prefs.getStringSet("saved_alerts", emptySet())?.toSet().orEmpty()
                val matchingNewCount = (0 until array.length()).count { index ->
                    val item = array.getJSONObject(index)
                    item.optInt("id").toString() in newIds &&
                        (keywords.isEmpty() || keywords.any { keyword ->
                            item.optString("title").contains(keyword, true) ||
                                item.optString("institution").contains(keyword, true)
                        })
                }
                if (matchingNewCount > 0) notifyNewListings(applicationContext, matchingNewCount)
                if (currentIds.isNotEmpty()) prefs.edit().putStringSet("known_listing_ids", currentIds).apply()
            }
            // Admin broadcasts are independent of the user's new-listing alert preference.
            pollAdminNotifications(applicationContext, prefs)
            Result.success()
        } catch (_: Exception) {
            Result.retry()
        } finally {
            connection?.disconnect()
        }
    }
}

private const val REMINDER_CHANNEL = "kamupusula_reminders"

private fun scheduleListingReminder(context: Context, listingId: Int, title: String, triggerAt: Long) {
    val intent = Intent(context, ReminderReceiver::class.java).apply {
        putExtra("listing_id", listingId)
        putExtra("title", title)
    }
    val pending = PendingIntent.getBroadcast(
        context, listingId, intent,
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
    )
    val alarm = context.getSystemService(Context.ALARM_SERVICE) as AlarmManager
    alarm.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerAt, pending)
}

class ReminderReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            manager.createNotificationChannel(NotificationChannel(
                REMINDER_CHANNEL, "KamuPusula hatırlatmaları", NotificationManager.IMPORTANCE_DEFAULT
            ))
        }
        if (Build.VERSION.SDK_INT >= 33 &&
            context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
        val title = intent.getStringExtra("title") ?: "KamuPusula hatırlatması"
        val notification = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(context, REMINDER_CHANNEL)
        } else {
            Notification.Builder(context)
        }.setSmallIcon(android.R.drawable.ic_dialog_info)
            .setContentTitle("Başvuru hatırlatması")
            .setContentText(title)
            .setAutoCancel(true)
            .build()
        manager.notify(intent.getIntExtra("listing_id", 0), notification)
    }
}

private fun pollAdminNotifications(context: Context, prefs: android.content.SharedPreferences) {
    if (Build.VERSION.SDK_INT >= 33 &&
        context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
    var connection: HttpURLConnection? = null
    try {
        val afterId = prefs.getLong("last_admin_notification_id", 0L)
        val base = BuildConfig.API_BASE_URL.trim().trimEnd('/')
        connection = (URL("$base/notifications?after_id=$afterId&limit=50").openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 10000
            readTimeout = 15000
            setRequestProperty("Accept", "application/json")
        }
        if (connection.responseCode !in 200..299) return
        val array = JSONArray(connection.inputStream.bufferedReader().use { it.readText() })
        var newestId = afterId
        for (index in 0 until array.length()) {
            val item = array.optJSONObject(index) ?: continue
            val id = item.optLong("id", 0L)
            if (id <= afterId) continue
            val title = item.optString("title").takeIf { it.isNotBlank() && it != "null" } ?: "KamuPusula"
            val body = item.optString("body").takeIf { it.isNotBlank() && it != "null" } ?: continue
            notifyAdminBroadcast(context, id, title, body)
            if (id > newestId) newestId = id
        }
        if (newestId > afterId) prefs.edit().putLong("last_admin_notification_id", newestId).apply()
    } catch (_: Exception) {
        // Broadcast polling is best-effort; it must not break new-listing checks.
    } finally {
        connection?.disconnect()
    }
}

private fun notifyAdminBroadcast(context: Context, id: Long, title: String, body: String) {
    if (Build.VERSION.SDK_INT >= 33 &&
        context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
    val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
    val channelId = "kamupusula_admin_broadcasts"
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        manager.createNotificationChannel(NotificationChannel(
            channelId, "KamuPusula duyuruları", NotificationManager.IMPORTANCE_DEFAULT
        ))
    }
    val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        Notification.Builder(context, channelId)
    } else {
        Notification.Builder(context)
    }
    manager.notify((10000L + (id % 1000000L)).toInt(),
        builder.setSmallIcon(android.R.drawable.ic_dialog_info)
            .setContentTitle(title)
            .setContentText(body)
            .setAutoCancel(true)
            .build())
}

private fun notifyNewListings(context: Context, count: Int) {
    if (Build.VERSION.SDK_INT >= 33 && context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
    val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) manager.createNotificationChannel(NotificationChannel("kamupusula_new_listings", "Yeni ilan bildirimleri", NotificationManager.IMPORTANCE_DEFAULT))
    val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) Notification.Builder(context, "kamupusula_new_listings") else Notification.Builder(context)
    manager.notify(7301, builder.setSmallIcon(android.R.drawable.ic_dialog_info).setContentTitle("KamuPusula · Yeni ilanlar").setContentText("$count yeni kamu personel ilanı yayımlandı.").setAutoCancel(true).build())
}
private fun scheduleLocalReminder(context: Context, listingId: Int, title: String, atMillis: Long) {
    val alarm = context.getSystemService(Context.ALARM_SERVICE) as AlarmManager
    val intent = Intent(context, ReminderReceiver::class.java).apply {
        putExtra("listing_id", listingId)
        putExtra("title", title)
    }
    val pending = PendingIntent.getBroadcast(
        context, listingId, intent,
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
    )
    alarm.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, atMillis, pending)
    Toast.makeText(context, "Hatırlatıcı telefona kaydedildi.", Toast.LENGTH_LONG).show()
}
private fun apiBase() = BuildConfig.API_BASE_URL.trim().trimEnd('/')

private fun jsonStringList(json: JSONObject?, key: String): List<String> {
    val array = json?.optJSONArray(key) ?: return emptyList()
    return buildList { for (i in 0 until array.length()) add(array.optString(i)) }
}

private fun isOfficialGovernmentSource(rawUrl: String): Boolean {
    return runCatching {
        val uri = Uri.parse(rawUrl)
        val host = (uri.host ?: "").lowercase().removePrefix("www.")
        uri.scheme == "https" && listOf("gov.tr", "edu.tr", "bel.tr", "k12.tr")
            .any { host == it || host.endsWith(".$it") }
    }.getOrDefault(false)
}

private fun parseOfficialSourceLinks(item: JSONObject): List<OfficialSourceLink> {
    val array = item.optJSONArray("source_links") ?: return emptyList()
    val found = linkedMapOf<String, OfficialSourceLink>()
    for (index in 0 until array.length()) {
        val entry = array.optJSONObject(index) ?: continue
        val url = entry.optString("source_url").takeIf { it.isNotBlank() && it != "null" } ?: continue
        if (isOfficialGovernmentSource(url)) {
            found[url] = OfficialSourceLink(url, entry.optString("source_name").takeIf { it.isNotBlank() && it != "null" } ?: "Resmî kurum duyurusu")
        }
    }
    return found.values.toList()
}

private fun parseMinimumKpssScore(rules: JSONObject?): Double? {
    if (rules == null) return null
    for (key in listOf("kpss_min_score", "minimum_kpss_score")) {
        if (rules.has(key) && !rules.isNull(key)) {
            val value = rules.optDouble(key, Double.NaN)
            if (value.isFinite() && value in 0.0..100.0) return value
        }
    }
    val requirement = rules.optString("score_requirement", "")
    val match = Regex("""(?i)(?:en\s+az|asgari|minimum)\s*[:：]?\s*(\d{2,3}(?:[.,]\d+)?)""").find(requirement)
    return match?.groupValues?.getOrNull(1)?.replace(',', '.')?.toDoubleOrNull()
}

private suspend fun fetchListings(query: String): ListingState = withContext(Dispatchers.IO) {
    val base = apiBase()
    if (base.isBlank()) return@withContext ListingState.Failed("KamuPusula sunucu adresi ayarlanmamış.")
    var connection: HttpURLConnection? = null
    try {
        val encoded = URLEncoder.encode(query.trim(), "UTF-8")
        val suffix = if (encoded.isBlank()) "" else "?q=$encoded"
        connection = (URL("$base/listings$suffix").openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 10000
            readTimeout = 20000
            setRequestProperty("Accept", "application/json")
        }
        val code = connection.responseCode
        if (code !in 200..299) return@withContext ListingState.Failed("KamuPusula sunucusu HTTP $code döndürdü.")
        val json = JSONArray(connection.inputStream.bufferedReader().use { it.readText() })
        val listings = buildList {
            for (i in 0 until json.length()) {
                val item = json.getJSONObject(i)
                val rules = item.optJSONObject("eligibility_rules")
                add(JobListing(
                    item.optInt("id"),
                    item.optString("institution", "Kamu kurumu"),
                    item.optString("title", "Başlıksız ilan"),
                    item.optString("description", ""),
                    item.optString("ai_readable_content").takeIf { it.isNotBlank() && it != "null" },
                    item.optString("deadline").takeIf { it.isNotBlank() && it != "null" },
                    item.optString("announcement_start_date").takeIf { it.isNotBlank() && it != "null" },
                    item.optString("application_start_date").takeIf { it.isNotBlank() && it != "null" },
                    item.optString("application_end_date").takeIf { it.isNotBlank() && it != "null" },
                    item.optJSONArray("positions")?.let { array -> buildList { for (index in 0 until array.length()) add(array.optString(index)) } } ?: emptyList(),
                    item.optString("source_url", ""),
                    parseOfficialSourceLinks(item),
                    item.optString("last_checked_at", ""),
                    item.optString("recruitment_type").takeIf { it.isNotBlank() && it != "null" },
                    item.optInt("vacancy_count").takeIf { it > 0 },
                    item.optString("application_method").takeIf { it.isNotBlank() && it != "null" },
                    item.optString("pdf_url").takeIf { it.isNotBlank() && it != "null" },
                    item.optString("city").takeIf { it.isNotBlank() && it != "null" },
                    item.optString("institution_type").takeIf { it.isNotBlank() && it != "null" },
                    jsonStringList(rules, "education_levels"),
                    jsonStringList(rules, "departments"),
                    jsonStringList(rules, "kpss_score_types"),
                    parseMinimumKpssScore(rules),
                    rules?.let { if (it.has("age_min")) it.optInt("age_min") else null },
                    rules?.let { if (it.has("age_max")) it.optInt("age_max") else null },
                    rules?.optString("age_as_of")?.takeIf { it.isNotBlank() && it != "null" },
                    rules?.optString("score_requirement")?.takeIf { it.isNotBlank() && it != "null" },
                    rules?.optString("exam_type")?.takeIf { it.isNotBlank() && it != "null" },
                    rules?.optString("application_place")?.takeIf { it.isNotBlank() && it != "null" },
                    rules?.optJSONArray("position_details")?.let { rows -> buildList {
                        for (rowIndex in 0 until rows.length()) {
                            val row = rows.optJSONObject(rowIndex) ?: continue
                            val heading = listOf(row.optString("title"), row.optString("vacancy"), row.optString("education"), row.optString("exam_type"))
                                .filter { it.isNotBlank() && it != "null" }.joinToString(" · ")
                            val extra = listOf("Görev tanımı" to row.optString("duty"), "Tercih sebepleri" to row.optString("preferences"), "Diğer şartlar" to row.optString("other_conditions"))
                                .filter { it.second.isNotBlank() && it.second != "null" }
                                .joinToString("\n\n") { "${it.first}: ${it.second}" }
                            add(listOf(heading, extra).filter { it.isNotBlank() }.joinToString("\n"))
                        }
                    } } ?: emptyList()
                ))
            }
        }
        if (listings.isEmpty()) ListingState.Failed("KamuPusula'da henüz yönetici tarafından onaylanmış ilan yok.")
        else ListingState.Loaded(listings)
    } catch (e: Exception) {
        ListingState.Failed(e.localizedMessage ?: "KamuPusula sunucusuna bağlanılamadı.")
    } finally {
        connection?.disconnect()
    }
}

private suspend fun fetchGuideContent(): List<GuideContent> = withContext(Dispatchers.IO) {
    val base = apiBase()
    if (base.isBlank()) return@withContext emptyList()
    var connection: HttpURLConnection? = null
    try {
        connection = (URL("$base/content").openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 10000
            readTimeout = 15000
            setRequestProperty("Accept", "application/json")
        }
        if (connection.responseCode !in 200..299) return@withContext emptyList()
        val json = JSONArray(connection.inputStream.bufferedReader().use { it.readText() })
        buildList {
            for (index in 0 until json.length()) {
                val row = json.optJSONObject(index) ?: continue
                val title = row.optString("title").takeIf { it.isNotBlank() && it != "null" } ?: continue
                val body = row.optString("body").takeIf { it.isNotBlank() && it != "null" } ?: continue
                add(GuideContent(row.optInt("id"), row.optString("content_type"), title, body))
            }
        }
    } catch (_: Exception) {
        emptyList()
    } finally {
        connection?.disconnect()
    }
}

private suspend fun checkEligibility(id: Int, profile: JSONObject): Result<EligibilityResult> = withContext(Dispatchers.IO) {
    val base = apiBase()
    if (base.isBlank()) return@withContext Result.failure(IllegalStateException("Sunucu adresi henüz ayarlanmadı."))
    var connection: HttpURLConnection? = null
    try {
        connection = (URL("$base/listings/$id/eligibility").openConnection() as HttpURLConnection).apply {
            requestMethod = "POST"; connectTimeout = 10000; readTimeout = 15000; doOutput = true
            setRequestProperty("Content-Type", "application/json; charset=utf-8")
            setRequestProperty("Accept", "application/json")
        }
        connection.outputStream.use { it.write(profile.toString().toByteArray(Charsets.UTF_8)) }
        val code = connection.responseCode
        val stream = if (code in 200..299) connection.inputStream else connection.errorStream
        val body = stream?.bufferedReader()?.use { it.readText() }.orEmpty()
        if (code !in 200..299) throw IllegalStateException("Sunucu yanıtı: HTTP $code")
        val json = JSONObject(body)
        fun array(name: String) = buildList {
            val values = json.optJSONArray(name) ?: return@buildList
            for (i in 0 until values.length()) add(values.optString(i))
        }
        Result.success(EligibilityResult(json.optString("status"), array("reasons"), array("missing_data"), json.optString("disclaimer")))
    } catch (e: Exception) {
        Result.failure(e)
    } finally { connection?.disconnect() }
}

@Composable
private fun KamuPusulaApp() {
    val context = LocalContext.current
    val prefs = remember { context.getSharedPreferences("kamupusula_local", android.content.Context.MODE_PRIVATE) }
    var search by remember { mutableStateOf("") }
    var tab by remember { mutableStateOf("Ana Sayfa") }
    var city by remember { mutableStateOf(prefs.getString("profile_city", "") ?: "") }
    var institution by remember { mutableStateOf(prefs.getString("institution_filter", "") ?: "") }
    var education by remember { mutableStateOf(prefs.getString("profile_education", "") ?: "") }
    var department by remember { mutableStateOf(prefs.getString("profile_department", "") ?: "") }
    var kpssType by remember { mutableStateOf(prefs.getString("profile_kpss_type", "") ?: "") }
    var kpssYear by remember { mutableStateOf(prefs.getString("profile_kpss_year", "") ?: "") }
    var kpssScore by remember { mutableStateOf(prefs.getString("profile_kpss_score", "") ?: "") }
    var birthDate by remember { mutableStateOf(prefs.getString("profile_birth_date", "") ?: "") }
    var notifications by remember { mutableStateOf(prefs.getBoolean("new_listing_notifications", false)) }
    var alertKeyword by remember { mutableStateOf("") }
    var savedAlerts by remember { mutableStateOf(prefs.getStringSet("saved_alerts", emptySet())?.toSet().orEmpty()) }
    var refresh by remember { mutableIntStateOf(0) }
    var selected by remember { mutableStateOf<JobListing?>(null) }
    var confirmClear by remember { mutableStateOf(false) }
    var highContrast by remember { mutableStateOf(prefs.getBoolean("high_contrast", false)) }
    var darkMode by remember { mutableStateOf(prefs.getBoolean("dark_mode", false)) }
    var selectedCalendarDate by remember { mutableStateOf(LocalDate.now()) }
    var onboardingStep by remember { mutableIntStateOf(if(prefs.getBoolean("onboarding_complete",false)) -1 else 0) }
    var onboardingEducation by remember { mutableStateOf(education) }
    var onboardingKpss by remember { mutableStateOf(kpssType) }
    var onboardingScore by remember { mutableStateOf(kpssScore) }
    var onboardingCities by remember { mutableStateOf(setOf("İzmir","Ankara")) }
    var onboardingInterests by remember { mutableStateOf(setOf("Personel alımı")) }
    var compareMode by remember { mutableStateOf(false) }
    var compareIds by remember { mutableStateOf(setOf<Int>()) }
    var savedSegment by remember { mutableStateOf("Kaydedilen") }
    var mapCity by remember { mutableStateOf("Ankara") }
    val state by produceState<ListingState>(ListingState.Loading, search, refresh) {
        value = ListingState.Loading
        value = fetchListings(search)
    }
    var guideRefresh by remember { mutableIntStateOf(0) }
    val guideContent by produceState<List<GuideContent>>(emptyList(), tab, guideRefresh) {
        if (tab == "Rehber") value = fetchGuideContent()
    }
    val listings = (state as? ListingState.Loaded)?.listings.orEmpty()
    val favoriteIds = prefs.getStringSet("favorite_ids", emptySet())?.toSet().orEmpty()
    val allListings = listings.filter { item ->
        search.isBlank() || item.title.contains(search, true) || item.institution.contains(search, true)
    }
    val filtered = allListings.filter { item ->
        (institution.isBlank() || item.institution.contains(institution, true)) &&
        profileCompatible(item, city, education, department, kpssType, kpssScore)
    }
    val today = LocalDate.now().toString()
    val publishedToday = listings.count { it.announcementStartDate?.take(10) == today }
    val closingToday = listings.count { (it.applicationEndDate ?: it.deadline)?.take(10) == today }
    val brand = Color(if(darkMode) 0xFF8FB3E8 else 0xFF1F3A5F)
    val brandDark = Color(if(darkMode) 0xFF8FB3E8 else 0xFF152A45)
    val pale = Color(if(darkMode) 0xFF2A323D else 0xFFEAF0F6)
    val page = Color(if(darkMode) 0xFF12161C else if(highContrast) 0xFFFFFFFF else 0xFFF7F8FA)
    val ink = Color(if(darkMode) 0xFFE8ECF2 else 0xFF1A2230)
    val muted = Color(if(darkMode) 0xFFA3ADBB else if(highContrast) 0xFF303030 else 0xFF5B6575)
    val white = Color(if(darkMode) 0xFF1B2129 else 0xFFFFFFFF)
    val scheme = if(darkMode) darkColorScheme(primary=brand,onPrimary=Color(0xFF12161C),primaryContainer=pale,onPrimaryContainer=ink,
        secondary=Color(0xFF2DD4BF),onSecondary=Color(0xFF0B1F1D),secondaryContainer=Color(0xFF173B38),onSecondaryContainer=Color(0xFFB7F7EC),
        background=page,surface=white,surfaceVariant=Color(0xFF2A323D),onBackground=ink,onSurface=ink,onSurfaceVariant=muted,outline=Color(0xFF2A323D),outlineVariant=Color(0xFF2A323D))
    else lightColorScheme(primary=Color(0xFF0E7C74),onPrimary=Color.White,primaryContainer=pale,onPrimaryContainer=brandDark,
        secondary=Color(0xFF1FB5A8),onSecondary=Color.White,secondaryContainer=Color(0xFFDDF4F2),onSecondaryContainer=brandDark,
        background=page,surface=white,surfaceVariant=Color(0xFFF0F3F7),onBackground=ink,onSurface=ink,onSurfaceVariant=muted,
        outline=Color(0xFFE3E7EE),outlineVariant=Color(0xFFE3E7EE))
    MaterialTheme(colorScheme=scheme) {
        Scaffold(containerColor=page,bottomBar={
            if (selected == null) Column {
                NavigationBar(containerColor=white,contentColor=brand) {
                    listOf("Ana Sayfa" to "⌂","Ara" to "⌕","Takvim" to "▣","Kaydedilenler" to "♡","Profil" to "♙").forEach { (name,glyph) ->
                        val target = when(name) { "Ara" -> "İlanlar"; "Kaydedilenler" -> "Favoriler"; else -> name }
                        NavigationBarItem(selected=tab==target,onClick={tab=target},icon={UiGlyph(glyph,Modifier.size(22.dp),if(tab==target) brand else muted)},
                            label={Text(name,style=MaterialTheme.typography.labelSmall,maxLines=1)})
                    }
                }
                AdMobBanner()
            }
        }) { padding ->
            Column(Modifier.fillMaxSize().padding(padding)) {
                Card(
                    modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp),
                    shape = RoundedCornerShape(12.dp),
                    colors = CardDefaults.cardColors(containerColor = Color(0xFFEAF2F8))
                ) {
                    Text(
                        "KamuPusula bağımsız bir bilgilendirme uygulamasıdır; hiçbir devlet kurumunu temsil etmez ve resmî devlet hizmeti sunmaz. Başvuru için ilgili kurumun resmî duyurusunu esas alın.",
                        modifier = Modifier.padding(12.dp),
                        style = MaterialTheme.typography.bodySmall,
                        color = Color(0xFF18354D)
                    )
                }
                if (onboardingStep >= 0) {
                    OnboardingFlow(step=onboardingStep, education=onboardingEducation, onEducation={onboardingEducation=it}, kpssType=onboardingKpss, onKpssType={onboardingKpss=it}, score=onboardingScore, onScore={onboardingScore=it}, cities=onboardingCities, onCities={onboardingCities=it}, interests=onboardingInterests, onInterests={onboardingInterests=it}, onNext={ next -> if(next<0){onboardingStep=-1;prefs.edit().putBoolean("onboarding_complete",true).apply()} else onboardingStep=next }, onFinish={ education=onboardingEducation;kpssType=onboardingKpss;kpssScore=onboardingScore;city=onboardingCities.joinToString(", ");prefs.edit().putString("profile_education",onboardingEducation).putString("profile_kpss_type",onboardingKpss).putString("profile_kpss_score",onboardingScore).putString("profile_city",city).putBoolean("profile_completed",true).putBoolean("onboarding_complete",true).apply();onboardingStep=-1 })
                } else if (selected != null) {
                    ListingDetailPage(selected!!,buildProfileJson(birthDate,education,department,kpssType,kpssYear,kpssScore),prefs){selected=null}
                } else Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal=18.dp)) {
                    Spacer(Modifier.height(14.dp))
                    if (tab=="Ana Sayfa") {
                        Row(Modifier.fillMaxWidth(),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically) {
                            Surface(color=brandDark,shape=RoundedCornerShape(16.dp),modifier=Modifier.size(48.dp)){Box(contentAlignment=androidx.compose.ui.Alignment.Center){Icon(Icons.Filled.Explore,null,tint=white,modifier=Modifier.size(30.dp))}}
                            Spacer(Modifier.width(10.dp))
                            Column(Modifier.weight(1f)){Text("Günaydın Ayşe",style=MaterialTheme.typography.titleLarge,fontWeight=FontWeight.ExtraBold,color=brandDark);Text("KamuPusula · Kariyerinin pusulası",style=MaterialTheme.typography.labelSmall,color=muted)}
                            IconButton(onClick={tab="Bildirimler"}){Icon(Icons.Filled.Notifications,null,tint=brand)}
                            IconButton(onClick={refresh++}){Icon(Icons.Filled.Refresh,null,tint=brand)}
                        }
                        Spacer(Modifier.height(16.dp))
                        Box(Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(brandDark)) {
                            Column(Modifier.fillMaxWidth().padding(20.dp),verticalArrangement=Arrangement.spacedBy(10.dp)) {
                                Row(verticalAlignment=androidx.compose.ui.Alignment.CenterVertically) {
                                    Surface(color=white.copy(alpha=.16f),shape=RoundedCornerShape(50.dp)){Text("  KAMU KARİYER REHBERİN  ",Modifier.padding(vertical=6.dp),color=white,style=MaterialTheme.typography.labelSmall,fontWeight=FontWeight.Bold)}
                                    Spacer(Modifier.weight(1f));Icon(Icons.Filled.Explore,null,tint=white,modifier=Modifier.size(38.dp))
                                }
                                Text(if(prefs.getBoolean("profile_completed",false)) "Sana uygun fırsatları keşfet" else "Kariyerindeki yeni fırsatları kaçırma",color=white,style=MaterialTheme.typography.headlineSmall,fontWeight=FontWeight.ExtraBold)
                                Text("Kamu ilanlarını tek yerde takip et. Şartlarını kontrol et, son başvuru tarihini kaçırma.",color=white.copy(alpha=.88f),style=MaterialTheme.typography.bodyMedium)
                                Row(horizontalArrangement=Arrangement.spacedBy(8.dp),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically) {
                                    Button(onClick={tab="Profil"},colors=ButtonDefaults.buttonColors(containerColor=white,contentColor=brandDark),shape=RoundedCornerShape(13.dp)){Text(if(prefs.getBoolean("profile_completed",false)) "Profilimi Güncelle" else "Profilini Oluştur")}
                                    TextButton(onClick={tab="İlanlar"}){Text("İlanları keşfet  →",color=white,fontWeight=FontWeight.Bold)}
                                }
                            }
                        }
                        Spacer(Modifier.height(14.dp))
                        OutlinedTextField(search,{search=it},modifier=Modifier.fillMaxWidth(),singleLine=true,placeholder={Row(verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){Icon(Icons.Filled.Search,null,tint=muted);Spacer(Modifier.width(8.dp));Text("Kurum, unvan veya meslek ara")}},shape=RoundedCornerShape(17.dp))
                        Spacer(Modifier.height(10.dp))
                        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(10.dp)) {
                            Card(Modifier.weight(1f),shape=RoundedCornerShape(16.dp),colors=CardDefaults.cardColors(containerColor=Color(0xFFEAF0F6))) {
                                Column(Modifier.fillMaxWidth().padding(13.dp),verticalArrangement=Arrangement.spacedBy(3.dp)) {
                                    Text("BUGÜN YAYIMLANAN",style=MaterialTheme.typography.labelSmall,color=brandDark,fontWeight=FontWeight.Bold)
                                    Text(publishedToday.toString(),style=MaterialTheme.typography.headlineSmall,color=brandDark,fontWeight=FontWeight.ExtraBold)
                                    Text("ilan",style=MaterialTheme.typography.labelSmall,color=muted)
                                }
                            }
                            Card(Modifier.weight(1f),shape=RoundedCornerShape(16.dp),colors=CardDefaults.cardColors(containerColor=Color(0xFFFFF0ED))) {
                                Column(Modifier.fillMaxWidth().padding(13.dp),verticalArrangement=Arrangement.spacedBy(3.dp)) {
                                    Text("BUGÜN BİTECEK",style=MaterialTheme.typography.labelSmall,color=Color(0xFF9E2929),fontWeight=FontWeight.Bold)
                                    Text(closingToday.toString(),style=MaterialTheme.typography.headlineSmall,color=Color(0xFFC62828),fontWeight=FontWeight.ExtraBold)
                                    Text("son başvuru",style=MaterialTheme.typography.labelSmall,color=Color(0xFF9E2929))
                                }
                            }
                        }
                        Spacer(Modifier.height(12.dp))
                        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(9.dp)) {
                            listOf(Triple(Icons.Filled.Description,"${listings.size}","Yayındaki ilan"),Triple(Icons.Filled.Favorite,"${favoriteIds.size}","Favorim"),Triple(Icons.Filled.Notifications,"${savedAlerts.size}","Kayıtlı alarm")).forEach { item ->
                                Card(Modifier.weight(1f),shape=RoundedCornerShape(17.dp),colors=CardDefaults.cardColors(containerColor=white),elevation=CardDefaults.cardElevation(1.dp)) {
                                    Column(Modifier.fillMaxWidth().padding(vertical=13.dp,horizontal=10.dp),horizontalAlignment=androidx.compose.ui.Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(4.dp)) {
                                        Icon(item.first,null,tint=brand,modifier=Modifier.size(20.dp))
                                        Text(item.second,style=MaterialTheme.typography.titleLarge,fontWeight=FontWeight.ExtraBold,color=brandDark)
                                        Text(item.third,style=MaterialTheme.typography.labelSmall,color=muted,maxLines=1)
                                    }
                                }
                            }
                        }
                        Spacer(Modifier.height(18.dp))
                        Text("Hızlı erişim",style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold,color=brandDark)
                        Spacer(Modifier.height(9.dp))
                        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween) {
                            listOf("Filtreler" to "☷","Favoriler" to "♡","Bildirimler" to "♧","Rehber" to "📚").forEach{(label,glyph)->
                                Column(horizontalAlignment=androidx.compose.ui.Alignment.CenterHorizontally,modifier=Modifier.clickable{tab=label}) {
                                    Surface(color=pale,shape=RoundedCornerShape(16.dp),modifier=Modifier.size(52.dp)){Box(contentAlignment=androidx.compose.ui.Alignment.Center){UiGlyph(glyph,Modifier.size(24.dp),brand)}}
                                    Spacer(Modifier.height(5.dp));Text(label,style=MaterialTheme.typography.labelSmall,fontWeight=FontWeight.SemiBold,color=ink)
                                }
                            }
                        }
                        Spacer(Modifier.height(20.dp))
                        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween,verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){
                            Column { Text("Sana uygun ilanlar",style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold,color=brandDark);Text("Profilinle açıkça çelişmeyen ilanlar",style=MaterialTheme.typography.labelSmall,color=muted) }
                            TextButton(onClick={tab="Filtreler"}){Text("Profili düzenle")}
                        }
                        when(val current=state){
                            ListingState.Loading->LinearProgressIndicator(Modifier.fillMaxWidth())
                            ListingState.NotConfigured->InfoPanel("Sunucu bağlantısı kurulamadı","Onaylanmış ilanlar bağlantı kurulduğunda gösterilecek.")
                            is ListingState.Failed->InfoPanel("İlanlar alınamadı",current.message){refresh++}
                            is ListingState.Loaded->{
                                if(filtered.isEmpty()) InfoPanel("Şimdilik eşleşme bulunamadı","Profil şartlarını güncelleyebilir veya tüm ilanları inceleyebilirsin.") { tab="Filtreler" }
                                else filtered.take(5).forEach{ListingPreviewCard(it,city,education,department,kpssType,kpssScore){selected=it}}
                            }
                        }
                        Spacer(Modifier.height(16.dp))
                        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween,verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){
                            Column { Text("Tüm ilanlar",style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold,color=brandDark);Text("${allListings.size} ilan · Profil filtresi uygulanmaz",style=MaterialTheme.typography.labelSmall,color=muted) }
                            TextButton(onClick={tab="İlanlar"}){Text("Hepsini gör  →")}
                        }
                        when(val current=state){
                            ListingState.Loading->Unit
                            ListingState.NotConfigured->Unit
                            is ListingState.Failed->Unit
                            is ListingState.Loaded->{
                                if(allListings.isEmpty()) InfoPanel("İlan bulunamadı","Arama kelimesini değiştirebilirsin.")
                                else allListings.take(5).forEach{ListingPreviewCard(it,city,education,department,kpssType,kpssScore){selected=it}}
                            }
                        }
                        Spacer(Modifier.height(8.dp))
                        Card(Modifier.fillMaxWidth().clickable{tab="Rehber"},shape=RoundedCornerShape(18.dp),colors=CardDefaults.cardColors(containerColor=Color(0xFFEAF2FF))) {
                            Row(Modifier.fillMaxWidth().padding(15.dp),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically) {
                                Icon(Icons.Filled.MenuBook,null,tint=brandDark,modifier=Modifier.size(28.dp));Spacer(Modifier.width(12.dp))
                                Column(Modifier.weight(1f)){Text("Kamu Kariyer Rehberi",fontWeight=FontWeight.Bold,color=brandDark);Text("KPSS, kadro türleri ve başvuru ipuçları",style=MaterialTheme.typography.bodySmall,color=muted)}
                                Icon(Icons.Filled.ArrowForward,null,tint=brandDark)
                            }
                        }
                    } else if(tab=="İlanlar") {
                        Column(Modifier.fillMaxWidth(),verticalArrangement=Arrangement.spacedBy(14.dp)){
                            Row(Modifier.fillMaxWidth(),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){
                                Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(3.dp)){
                                    Text("KAMUPUSULA",style=MaterialTheme.typography.labelSmall,color=brand,fontWeight=FontWeight.ExtraBold,letterSpacing=1.4.sp)
                                    Text("Kamu ilanlarını keşfet",style=MaterialTheme.typography.headlineSmall,color=ink,fontWeight=FontWeight.ExtraBold)
                                    Text("Sana uygun fırsatları tek yerde bul.",style=MaterialTheme.typography.bodySmall,color=muted)
                                }
                                Surface(color=pale,shape=RoundedCornerShape(16.dp),modifier=Modifier.size(48.dp)){
                                    Box(contentAlignment=androidx.compose.ui.Alignment.Center){Icon(Icons.Filled.Explore,null,tint=brand,modifier=Modifier.size(27.dp))}
                                }
                            }
                            Box(Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(brandDark)){
                                Column(Modifier.fillMaxWidth().padding(18.dp),verticalArrangement=Arrangement.spacedBy(5.dp)){
                                    Text("YENİ FIRSATLAR",style=MaterialTheme.typography.labelSmall,color=Color.White.copy(alpha=.78f),fontWeight=FontWeight.Bold,letterSpacing=1.2.sp)
                                    Text("Hayalindeki kamu\nkariyerine bir adım daha.",style=MaterialTheme.typography.titleLarge,color=Color.White,fontWeight=FontWeight.ExtraBold,lineHeight=27.sp)
                                    Text("${allListings.size} ilan şu anda listeleniyor",style=MaterialTheme.typography.bodySmall,color=Color.White.copy(alpha=.86f))
                                }
                            }
                            OutlinedTextField(
                                search,{search=it},modifier=Modifier.fillMaxWidth(),
                                singleLine=true,
                                placeholder={Text("Kurum, unvan veya meslek ara")},
                                leadingIcon={Icon(Icons.Filled.Search,null,tint=brand)},
                                shape=RoundedCornerShape(16.dp),
                                colors=androidx.compose.material3.OutlinedTextFieldDefaults.colors(
                                    focusedBorderColor=brand,unfocusedBorderColor=Color(0xFFE3DDFB),
                                    focusedContainerColor=Color.White,unfocusedContainerColor=Color.White
                                )
                            )
                            Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),horizontalArrangement=Arrangement.spacedBy(8.dp)){ listOf("İl" to city,"Eğitim" to education,"KPSS" to kpssType,"Kurum" to institution).forEach{(label,value)->AssistChip(onClick={tab="Filtreler"},label={Text(label+" ▾"+if(value.isBlank()) "" else " · "+value, maxLines=1)})} }
                            Row(Modifier.fillMaxWidth(),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){
                                Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(2.dp)){
                                    Text("Güncel ilanlar",style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.ExtraBold,color=ink)
                                    Text("${allListings.size} fırsat listeleniyor",style=MaterialTheme.typography.labelSmall,color=muted)
                                }
                                Row(horizontalArrangement=Arrangement.spacedBy(6.dp),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){
                                androidx.compose.material3.OutlinedButton(onClick={tab="Harita"},shape=RoundedCornerShape(12.dp)){Text("Harita")}
                                androidx.compose.material3.OutlinedButton(onClick={compareMode=!compareMode;compareIds=emptySet()},shape=RoundedCornerShape(12.dp)){Text(if(compareMode) "Seçimi bitir" else "Karşılaştır")}
                                androidx.compose.material3.OutlinedButton(
                                    onClick={tab="Filtreler"},
                                    shape=RoundedCornerShape(12.dp),
                                    border=androidx.compose.foundation.BorderStroke(1.dp,Color(0xFFDED6FA))
                                ){
                                    Icon(Icons.Filled.Tune,null,tint=brand,modifier=Modifier.size(17.dp))
                                    Spacer(Modifier.width(6.dp))
                                    Text("Filtrele",color=brand,fontWeight=FontWeight.Bold)
                                }
                                }
                            }
                            if(compareMode){ Text(compareIds.size.toString()+"/3 ilan seçildi",style=MaterialTheme.typography.labelMedium,color=brand);Button(onClick={tab="Karşılaştır"},enabled=compareIds.size>=2,modifier=Modifier.fillMaxWidth()){Text("Seçilen ilanları karşılaştır")} }
                            when(val current=state){
                                ListingState.Loading->LinearProgressIndicator(Modifier.fillMaxWidth(),color=brand)
                                ListingState.NotConfigured->InfoPanel("Bağlantı kurulamadı","İlanlar sunucudan yüklenecek.")
                                is ListingState.Failed->InfoPanel("İlanlar alınamadı",current.message){refresh++}
                                is ListingState.Loaded->if(compareMode) allListings.forEach{item->Row(verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){Checkbox(checked=item.id in compareIds,onCheckedChange={checked->compareIds=if(checked){if(compareIds.size<3)compareIds+item.id else compareIds}else compareIds-item.id});Box(Modifier.weight(1f)){ListingPreviewCard(item,city,education,department,kpssType,kpssScore){selected=item}}}} else ListingFeedWithAds(allListings,city,education,department,kpssType,kpssScore){selected=it}
                            }
                        }
                    } else if(tab=="Filtreler") {
                        ScreenHeader("Gelişmiş Filtreler","Aradığınız ilanları hassas şekilde filtreleyin")
                        FilterField("Şehir Seçin",city,{city=it},"Tüm Şehirler")
                        FilterField("Kurum Seçin",institution,{institution=it},"Tüm Kurumlar")
                        FilterField("Eğitim Durumu",education,{education=it},"Lise / Ön lisans / Lisans")
                        FilterField("Bölüm",department,{department=it},"Tüm Bölümler")
                        FilterField("KPSS Puan Türü",kpssType,{kpssType=it},"P3 / P93 / P94")
                        FilterField("KPSS En Az Puan",kpssScore,{kpssScore=it},"Örn. 70")
                        Button(onClick={prefs.edit().putString("profile_city",city).putString("institution_filter",institution).putString("profile_education",education).putString("profile_department",department).putString("profile_kpss_type",kpssType).putString("profile_kpss_score",kpssScore).apply();tab="İlanlar";refresh++},modifier=Modifier.fillMaxWidth(),shape=RoundedCornerShape(14.dp)){Text("⌄  Filtreleri Uygula")}
                        OutlinedButton(onClick={city="";institution="";education="";department="";kpssType="";kpssScore=""},modifier=Modifier.fillMaxWidth()){Text("Filtreleri Temizle")}
                    } else if(tab=="Harita") {
                        ScreenHeader("Harita","İllere göre kamu ilanlarını keşfedin")
                        Text("İl bazında ilan sayıları",style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold,color=brand)
                        val cityCounts=listings.groupBy{it.city?.takeIf(String::isNotBlank) ?: "Şehir belirtilmedi"}.mapValues{it.value.size}.toList().sortedByDescending{it.second}
                        Card(Modifier.fillMaxWidth(),shape=RoundedCornerShape(20.dp),colors=CardDefaults.cardColors(containerColor=MaterialTheme.colorScheme.surfaceVariant),border=androidx.compose.foundation.BorderStroke(1.dp,MaterialTheme.colorScheme.outline)){
                            Column(Modifier.fillMaxWidth().padding(16.dp),verticalArrangement=Arrangement.spacedBy(12.dp)){
                                Text("Türkiye · İlan dağılımı",fontWeight=FontWeight.Bold,color=brand)
                                listOf("Ankara","İzmir","Aydın","Bursa","Konya").forEach{name-> val count=cityCounts.firstOrNull{it.first.contains(name,true)}?.second ?: 0; Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(if(mapCity==name) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surface).clickable{mapCity=name;city=name}.padding(12.dp),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){Surface(color=if(mapCity==name) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.secondary,shape=RoundedCornerShape(50),modifier=Modifier.size(42.dp)){Box(contentAlignment=androidx.compose.ui.Alignment.Center){Text(count.toString(),color=if(mapCity==name) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSecondary,fontWeight=FontWeight.Bold)}}; Spacer(Modifier.width(12.dp));Column(Modifier.weight(1f)){Text(name,fontWeight=FontWeight.SemiBold,color=MaterialTheme.colorScheme.onSurface);Text("İl ilanlarını görüntüle",style=MaterialTheme.typography.labelSmall,color=muted)};Text(count.toString()+" ilan",fontWeight=FontWeight.Bold,color=brand)} }
                            }
                        }
                        Spacer(Modifier.height(12.dp));Text(mapCity+" ilanları",style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold,color=brand)
                        listings.filter{it.city?.contains(mapCity,true)==true}.forEach{ListingPreviewCard(it,city,education,department,kpssType,kpssScore){selected=it}}
                    } else if(tab=="Karşılaştır") {
                        ScreenHeader("İlanları karşılaştır","En fazla üç ilanı yan yana inceleyin")
                        Text("Karşılaştırılacak ilanlar",fontWeight=FontWeight.Bold,color=brand)
                        allListings.forEach{item->Row(Modifier.fillMaxWidth().clickable{compareIds=if(item.id in compareIds) compareIds-item.id else if(compareIds.size<3) compareIds+item.id else compareIds}.padding(vertical=6.dp),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){Checkbox(checked=item.id in compareIds,onCheckedChange={checked->compareIds=if(checked){if(compareIds.size<3)compareIds+item.id else compareIds}else compareIds-item.id});Column(Modifier.weight(1f)){Text(item.title,fontWeight=FontWeight.SemiBold);Text(item.institution,style=MaterialTheme.typography.labelSmall,color=muted)}}}
                        val chosen=allListings.filter{it.id in compareIds}
                        if(chosen.isNotEmpty()){Text("Karşılaştırma tablosu",style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold,color=brand);chosen.forEach{item->Card(Modifier.fillMaxWidth().padding(vertical=4.dp),border=androidx.compose.foundation.BorderStroke(1.dp,MaterialTheme.colorScheme.outline)){Column(Modifier.padding(12.dp)){Text(item.title,fontWeight=FontWeight.Bold);Text("Kadro: "+(item.vacancyCount?.toString() ?: "Belirtilmemiş"));Text("Maaş: İlanda belirtilmemiş");Text("Şehir: "+(item.city ?: "Belirtilmemiş"));Text("KPSS: "+item.allowedKpssTypes.joinToString().ifBlank{"Belirtilmemiş"});Text("Son tarih: "+(item.applicationEndDate ?: item.deadline ?: "Belirtilmemiş"));Text("Uygunluk: "+(profileMatchPercent(item,city,education,department,kpssType,kpssScore)?.let{"%"+it} ?: "Hesaplanamadı"))}}}}
                    } else if(tab=="Takvim") {
                        ScreenHeader("Takvim","Başvuru ve sınav tarihlerini takip edin")
                        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween,verticalAlignment=androidx.compose.ui.Alignment.CenterVertically) {
                            Text(selectedCalendarDate.month.getDisplayName(java.time.format.TextStyle.FULL, java.util.Locale("tr","TR")) + " " + selectedCalendarDate.year,style=MaterialTheme.typography.titleLarge,fontWeight=FontWeight.Bold,color=brand)
                            Row { IconButton(onClick={selectedCalendarDate=selectedCalendarDate.minusMonths(1)}){Text("‹",fontSize=24.sp)}; IconButton(onClick={selectedCalendarDate=selectedCalendarDate.plusMonths(1)}){Text("›",fontSize=24.sp)} }
                        }
                        val firstDay=selectedCalendarDate.withDayOfMonth(1); val offset=firstDay.dayOfWeek.value-1; val days=firstDay.lengthOfMonth()
                        val events=listings.mapNotNull { item -> (item.applicationEndDate ?: item.deadline)?.take(10)?.let { raw -> runCatching { LocalDate.parse(raw) }.getOrNull()?.let { it.dayOfMonth to item } } }.filter { it.first in 1..days }
                        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){ listOf("Pzt","Sal","Çar","Per","Cum","Cmt","Paz").forEach { Text(it,modifier=Modifier.weight(1f),textAlign=androidx.compose.ui.text.style.TextAlign.Center,style=MaterialTheme.typography.labelSmall,color=muted) } }
                        for(week in 0..((offset+days-1)/7)) { Row(Modifier.fillMaxWidth()) { for(col in 0..6) { val day=week*7+col-offset+1; Box(Modifier.weight(1f).height(46.dp).padding(2.dp).clip(RoundedCornerShape(10.dp)).background(if(day==selectedCalendarDate.dayOfMonth) Color(0xFF1FB5A8).copy(alpha=.16f) else Color.Transparent).clickable(enabled=day in 1..days){selectedCalendarDate=firstDay.withDayOfMonth(day)},contentAlignment=androidx.compose.ui.Alignment.Center) { if(day in 1..days) Column(horizontalAlignment=androidx.compose.ui.Alignment.CenterHorizontally) { Text(day.toString(),color=ink); if(events.any{it.first==day}) Box(Modifier.size(5.dp).clip(RoundedCornerShape(50)).background(Color(0xFFD92D20))) } } } } }
                        Spacer(Modifier.height(12.dp)); Text("Son başvuru tarihleri",style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold,color=brand)
                        val selectedEvents=events.filter{it.first==selectedCalendarDate.dayOfMonth}.map{it.second}
                        if(selectedEvents.isEmpty()) InfoPanel("Bu gün için kayıtlı tarih yok","İlanların son başvuru tarihleri burada görüntülenir.") else selectedEvents.forEach{ListingPreviewCard(it,city,education,department,kpssType,kpssScore){selected=it}}
                    } else if(tab=="Favoriler") {
                        ScreenHeader("Kaydedilenler","Kaydettiklerinizin başvuru sürecini takip edin")
                        SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()){ listOf("Kaydedilen","Başvurduklarım","Sonuç Bekleyen").forEachIndexed{index,label->SegmentedButton(selected=savedSegment==label,onClick={savedSegment=label},shape=SegmentedButtonDefaults.itemShape(index,3)){Text(label,style=MaterialTheme.typography.labelSmall)}} }
                        val favorites=filtered.filter{favoriteIds.contains(it.id.toString())}
                        val visibleFavorites=when(savedSegment){"Başvurduklarım"->favorites.filter{prefs.getStringSet("applied_ids",emptySet())?.contains(it.id.toString())==true};"Sonuç Bekleyen"->favorites.filter{prefs.getStringSet("waiting_ids",emptySet())?.contains(it.id.toString())==true};else->favorites}
                        when(val current=state){ListingState.Loading->LinearProgressIndicator(Modifier.fillMaxWidth());ListingState.NotConfigured->InfoPanel("Bağlantı kurulamadı","Favori ilanlar sunucudan yüklenecek.");is ListingState.Failed->InfoPanel("Favoriler yüklenemedi",current.message);is ListingState.Loaded->if(visibleFavorites.isEmpty())InfoPanel("Bu listede ilan yok","İlan kartındaki kaydetme simgesiyle listenizi oluşturabilirsiniz.")else ListingFeedWithAds(visibleFavorites,city,education,department,kpssType,kpssScore){selected=it}}
                    } else if(tab=="Bildirimler") {
                        ScreenHeader("Bildirimler","Size uygun yeni ilanlardan haberdar olun")
                        Card(shape=RoundedCornerShape(18.dp),colors=CardDefaults.cardColors(containerColor=pale)){
                            Row(Modifier.fillMaxWidth().padding(16.dp),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){
                                Column(Modifier.weight(1f)){Text("Yeni İlan Bildirimleri",fontWeight=FontWeight.Bold);Text("Yeni ilanlar geldiğinde telefonunuza bildirim gönder.",style=MaterialTheme.typography.bodySmall,color=muted)}
                                Switch(checked=notifications,onCheckedChange={enabled->if(enabled&&Build.VERSION.SDK_INT>=33&&context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED)(context as? Activity)?.requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS),7401);notifications=enabled;prefs.edit().putBoolean("new_listing_notifications",enabled).apply()})
                            }
                        }
                        Spacer(Modifier.height(16.dp))
                        Text("Anahtar kelime alarmları",style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold)
                        Text("Örn. Büro personeli, mühendis, belediye. Yeni ilan başlığı veya kurum adı eşleşirse bildirim alırsınız.",style=MaterialTheme.typography.bodySmall,color=muted)
                        OutlinedTextField(alertKeyword,{alertKeyword=it},modifier=Modifier.fillMaxWidth(),singleLine=true,label={Text("Takip edilecek kelime")},shape=RoundedCornerShape(14.dp))
                        Button(onClick={
                            val keyword=alertKeyword.trim()
                            if(keyword.isNotBlank()){
                                savedAlerts=savedAlerts+keyword
                                prefs.edit().putStringSet("saved_alerts",savedAlerts).apply()
                                alertKeyword=""
                                Toast.makeText(context,"Alarm kaydedildi.",Toast.LENGTH_SHORT).show()
                            }
                        },modifier=Modifier.fillMaxWidth()){Row(verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){Icon(Icons.Filled.Notifications,null);Text(" Alarmı kaydet")}}
                        savedAlerts.forEach { keyword ->
                            Row(Modifier.fillMaxWidth().padding(vertical=3.dp),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically) {
                                Row(Modifier.weight(1f),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){Icon(Icons.Filled.Notifications,null,tint=brand);Spacer(Modifier.width(8.dp));Text(keyword,style=MaterialTheme.typography.bodyMedium)}
                                TextButton(onClick={
                                    savedAlerts=savedAlerts-keyword
                                    prefs.edit().putStringSet("saved_alerts",savedAlerts).apply()
                                }){Text("Sil")}
                            }
                        }
                        Spacer(Modifier.height(14.dp));Text("Son eklenen ilanlar",style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold)
                        ListingFeedWithAds(listings.take(8),city,education,department,kpssType,kpssScore){selected=it}
                    } else if(tab=="Rehber") {
                        ScreenHeader("Kamu Kariyer Rehberi","Terimler, sık sorulan sorular ve ilk kullanım rehberi")
                        if (guideContent.isEmpty()) {
                            InfoPanel("Rehber içeriği yüklenemedi","İçerikler KamuPusula sunucusundan alınır. Bağlantınızı kontrol edip yeniden deneyin.") { guideRefresh++ }
                        } else {
                            listOf("term" to "Terim sözlüğü", "faq" to "Sık sorulan sorular", "onboarding" to "İlk kullanım rehberi").forEach { (kind, heading) ->
                                val entries = guideContent.filter { it.type == kind }
                                if (entries.isNotEmpty()) {
                                    Text(heading,style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold,color=brand)
                                    entries.forEach { entry ->
                                        Card(Modifier.fillMaxWidth().padding(bottom=8.dp),shape=RoundedCornerShape(18.dp),colors=CardDefaults.cardColors(containerColor=white),border=androidx.compose.foundation.BorderStroke(1.dp,MaterialTheme.colorScheme.outline)) {
                                            Column(Modifier.fillMaxWidth().padding(16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {
                                                Text(entry.title,style=MaterialTheme.typography.titleSmall,fontWeight=FontWeight.Bold,color=brandDark)
                                                Text(entry.body,style=MaterialTheme.typography.bodyMedium,color=ink,lineHeight=MaterialTheme.typography.bodyLarge.lineHeight)
                                            }
                                        }
                                    }
                                }
                            }
                            Text("Bilgilendirme: Başvuru koşulları ve güncel mevzuat için her zaman ilgili kurumun resmî ilanını esas alın.",style=MaterialTheme.typography.bodySmall,color=muted)
                        }
                    } else {
                        ScreenHeader("Profilim","Tercihlerinizi tamamlayın, size uygun ilanları bulun")
                        val completion= listOf(city,education,department,kpssType,kpssScore,birthDate).count{it.isNotBlank()}/6f
                        Text("%"+(completion*100).toInt()+" tamamlandı",fontWeight=FontWeight.Bold,color=brand)
                        LinearProgressIndicator(progress={completion},modifier=Modifier.fillMaxWidth().height(7.dp).clip(RoundedCornerShape(50.dp)))
                        Text(if(kpssScore.isBlank()) "KPSS puanı ekleyin" else "Profil bilgileriniz kaydedildi",style=MaterialTheme.typography.bodySmall,color=muted)
                        Card(shape=RoundedCornerShape(20.dp),colors=CardDefaults.cardColors(containerColor=brand)){
                            Column(Modifier.fillMaxWidth().padding(18.dp)){Row(verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){Icon(Icons.Filled.Person,null,tint=white);Spacer(Modifier.width(8.dp));Text("KamuPusula Üyesi",color=white,fontWeight=FontWeight.Bold)};Spacer(Modifier.height(8.dp));Text("KPSS PROFİLİM",color=white.copy(alpha=.8f));Text(if(kpssScore.isBlank())"KPSS puanını ekle" else "Puan: $kpssScore",color=white,style=MaterialTheme.typography.headlineMedium,fontWeight=FontWeight.Bold);Text("$kpssYear KPSS  ·  $kpssType",color=white)}
                        }
                        Spacer(Modifier.height(14.dp))
                        FilterField("Tercih Ettiğim Şehir",city,{city=it},"Ankara, İstanbul, İzmir")
                        FilterField("Eğitim Durumu",education,{education=it},"Lise / Ön lisans / Lisans")
                        FilterField("Bölüm",department,{department=it},"Bölümünüz")
                        FilterField("KPSS Puan Türü",kpssType,{kpssType=it},"P3 / P93 / P94")
                        FilterField("KPSS Sınav Yılı",kpssYear,{kpssYear=it},"2024")
                        FilterField("KPSS Puanı",kpssScore,{kpssScore=it},"85,50")
                        FilterField("Doğum Tarihi",birthDate,{birthDate=it},"YYYY-AA-GG")
                        Button(onClick={prefs.edit().putString("profile_city",city).putString("profile_education",education).putString("profile_department",department).putString("profile_kpss_type",kpssType).putString("profile_kpss_year",kpssYear).putString("profile_kpss_score",kpssScore).putString("profile_birth_date",birthDate).putBoolean("profile_completed",true).apply();Toast.makeText(context,"Profiliniz kaydedildi.",Toast.LENGTH_SHORT).show()},modifier=Modifier.fillMaxWidth(),shape=RoundedCornerShape(14.dp)){Text("Profilimi Kaydet")}
                        Spacer(Modifier.height(12.dp))
                        Card(Modifier.fillMaxWidth().clickable{tab="Rehber"},shape=RoundedCornerShape(16.dp),colors=CardDefaults.cardColors(containerColor=pale)) {
                            Column(Modifier.padding(16.dp)) {
                                Row(verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){Icon(Icons.Filled.MenuBook,null,tint=brandDark);Spacer(Modifier.width(8.dp));Text("Kamu Kariyer Rehberi",fontWeight=FontWeight.Bold,color=brandDark)}
                                Text("4/A–4/B, KPSS puan türleri, nitelik kodları ve sınav takvimi",style=MaterialTheme.typography.bodySmall,color=muted)
                            }
                        }
                        Card(Modifier.fillMaxWidth(),shape=RoundedCornerShape(16.dp)) {
                            Row(Modifier.fillMaxWidth().padding(14.dp),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically) {
                                Column(Modifier.weight(1f)){Text("Yüksek kontrast",fontWeight=FontWeight.Bold);Text("Metin ve butonları daha belirgin gösterir.",style=MaterialTheme.typography.bodySmall,color=muted)}
                                Switch(checked=highContrast,onCheckedChange={highContrast=it;prefs.edit().putBoolean("high_contrast",it).apply()})
                            }
                        }
                        Card(Modifier.fillMaxWidth(),shape=RoundedCornerShape(16.dp)) {
                            Row(Modifier.fillMaxWidth().padding(14.dp),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically) {
                                Column(Modifier.weight(1f)){Text("Karanlık mod",fontWeight=FontWeight.Bold);Text("Düşük ışıkta daha rahat kullanım.",style=MaterialTheme.typography.bodySmall,color=muted)}
                                Switch(checked=darkMode,onCheckedChange={darkMode=it;prefs.edit().putBoolean("dark_mode",it).apply()})
                            }
                        }
                        Card(Modifier.fillMaxWidth(), shape=RoundedCornerShape(16.dp), colors=CardDefaults.cardColors(containerColor=pale)) {
                            Column(Modifier.fillMaxWidth().padding(16.dp), verticalArrangement=Arrangement.spacedBy(8.dp)) {
                                Text("KamuPusula hakkında", style=MaterialTheme.typography.titleMedium, fontWeight=FontWeight.Bold, color=brandDark)
                                Text("KamuPusula bağımsız bir bilgilendirme ve ilan takip uygulamasıdır. Herhangi bir devlet kurumunu, bakanlığı veya belediyeyi temsil etmez. Resmî devlet hizmeti sunmaz, başvuru kabul etmez ve kamu kurumlarıyla resmî bağlantısı veya ortaklığı bulunmaz.", style=MaterialTheme.typography.bodySmall, color=ink)
                                Text("İlanlar keşif amacıyla listelenir. Başvuru şartları, tarihler ve güncellik için ilgili kurumun kendi resmî duyurusu esas alınmalıdır.", style=MaterialTheme.typography.bodySmall, color=ink)
                                Text("Resmî bilgi kaynakları", fontWeight=FontWeight.Bold, color=brandDark)
                                TextButton(onClick={runCatching { context.startActivity(Intent(Intent.ACTION_VIEW,Uri.parse("https://kariyerkapisi.gov.tr/isealim"))) }}) { Text("Kariyer Kapısı – Resmî ilanlar ↗") }
                                TextButton(onClick={runCatching { context.startActivity(Intent(Intent.ACTION_VIEW,Uri.parse("https://www.osym.gov.tr/"))) }}) { Text("ÖSYM – Resmî duyurular ↗") }
                                Text("Diğer ilanlarda ilgili kamu kurumunun kendi resmî internet sitesi kaynak alınır.", style=MaterialTheme.typography.bodySmall, color=muted)
                            }
                        }
                        OutlinedButton(onClick={confirmClear=true},modifier=Modifier.fillMaxWidth()){Text("Cihazımdaki verileri sil")}
                    }
                    Spacer(Modifier.height(20.dp))
                }
            }
        }
        if(confirmClear)AlertDialog(onDismissRequest={confirmClear=false},title={Text("Telefondaki veriler silinsin mi?")},text={Text("Profil, tercihler ve favoriler bu cihazdan silinir.")},confirmButton={TextButton(onClick={prefs.edit().clear().apply();city="";institution="";education="";department="";kpssType="";kpssYear="";kpssScore="";birthDate="";notifications=false;confirmClear=false;refresh++}){Text("Sil")}},dismissButton={TextButton(onClick={confirmClear=false}){Text("Vazgeç")}})
    }
}


@Composable
private fun OnboardingFlow(
    step:Int, education:String, onEducation:(String)->Unit,
    kpssType:String, onKpssType:(String)->Unit, score:String, onScore:(String)->Unit,
    cities:Set<String>, onCities:(Set<String>)->Unit,
    interests:Set<String>, onInterests:(Set<String>)->Unit,
    onNext:(Int)->Unit, onFinish:()->Unit
) {
    val title = when(step) { 0 -> "Size uygun kamu ilanlarını bulun"; 1 -> "Eğitim düzeyiniz"; 2 -> "KPSS bilgilerinizi ekleyin"; 3 -> "Tercih ettiğiniz şehirler"; 4 -> "İlgi alanlarınız"; 5 -> "Yeni ilanları kaçırmayın"; else -> "Size uygun ilanları bulduk" }
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).verticalScroll(rememberScrollState()).padding(horizontal=24.dp, vertical=28.dp),horizontalAlignment=androidx.compose.ui.Alignment.CenterHorizontally,verticalArrangement=Arrangement.Center) {
        if(step in 1..4) {
            LinearProgressIndicator(progress={step/4f},modifier=Modifier.fillMaxWidth().height(6.dp).clip(RoundedCornerShape(50)))
            Spacer(Modifier.height(18.dp))
            Text("$step/4",style=MaterialTheme.typography.labelMedium,color=MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Surface(color=MaterialTheme.colorScheme.primaryContainer,shape=RoundedCornerShape(24.dp),modifier=Modifier.size(88.dp)) {
            Box(contentAlignment=androidx.compose.ui.Alignment.Center) {
                Icon(if(step==5) Icons.Filled.Notifications else Icons.Filled.Business,contentDescription="Kamu kurumu ve belge",modifier=Modifier.size(48.dp),tint=MaterialTheme.colorScheme.primary)
            }
        }
        Spacer(Modifier.height(24.dp))
        Text(title,style=MaterialTheme.typography.headlineSmall,fontWeight=FontWeight.Bold,color=MaterialTheme.colorScheme.primary)
        Spacer(Modifier.height(10.dp))
        when(step) {
            0 -> Text("Personel alımı, başvuru tarihleri ve size uygun fırsatlar tek yerde.",style=MaterialTheme.typography.bodyLarge,color=MaterialTheme.colorScheme.onSurfaceVariant)
            1 -> listOf("Ortaöğretim","Ön lisans","Lisans","Yüksek lisans","Doktora").forEach { value -> Row(Modifier.fillMaxWidth().clickable{onEducation(value)}.padding(8.dp),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){RadioButton(education==value,{onEducation(value)});Text(value)} }
            2 -> { FilterField("KPSS puan türü",kpssType,onKpssType,"P3 / P93 / P94");FilterField("KPSS puanı",score,onScore,"Örn. 82,50") }
            3 -> listOf("İzmir","Ankara","Aydın","Bursa","Konya","İstanbul").forEach { value -> FilterChip(selected=value in cities,onClick={onCities(if(value in cities)cities-value else cities+value)},label={Text(value)}) }
            4 -> listOf("Personel alımı","İhale","Duyuru","Sonuç","Zabıta","Sağlık","Büro personeli","Tekniker").forEach { value -> FilterChip(selected=value in interests,onClick={onInterests(if(value in interests)interests-value else interests+value)},label={Text(value)}) }
            5 -> Text("Tercih ettiğiniz şehir ve mesleklerde yeni ilan yayımlandığında bildirim alabilirsiniz. Bildirim iznini daha sonra ayarlardan değiştirebilirsiniz.",style=MaterialTheme.typography.bodyLarge,color=MaterialTheme.colorScheme.onSurfaceVariant)
            else -> Text("Profil tercihlerinize göre ilanları filtreleyebilirsiniz. Dilediğiniz zaman profilinizi güncelleyebilirsiniz.",style=MaterialTheme.typography.bodyLarge,color=MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Spacer(Modifier.height(28.dp))
        Button(onClick={when(step){0->onNext(1);1->onNext(2);2->onNext(3);3->onNext(4);4->onNext(5);5->onNext(6);else->onFinish()}},modifier=Modifier.fillMaxWidth().height(52.dp),shape=RoundedCornerShape(12.dp)) {
            Text(when(step){0->"Başlayalım";5->"Bildirimlere izin ver";6->"İlanları gör";else->"Devam et"},fontWeight=FontWeight.SemiBold)
        }
        if(step==0) TextButton(onClick={onNext(-1)}){Text("Giriş yap")}
        if(step in 1..5) TextButton(onClick={onNext(step+1)}){Text("Şimdi değil")}
        if(step==6) Text("Size uygun ilanlar, profil bilgilerinizle eşleştirilecek.",style=MaterialTheme.typography.labelSmall,color=MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
private fun UiGlyph(glyph: String, modifier: Modifier = Modifier, tint: Color = MaterialTheme.colorScheme.primary) {
    val vector = when (glyph) {
        "⌂" -> Icons.Filled.Home
        "⌕" -> Icons.Filled.Search
        "♡", "♥" -> Icons.Filled.Favorite
        "♧", "🔔" -> Icons.Filled.Notifications
        "♙" -> Icons.Filled.Person
        "☷" -> Icons.Filled.Tune
        "▣" -> Icons.Filled.CalendarToday
        "◷" -> Icons.Filled.AccessTime
        "♟" -> Icons.Filled.Group
        "▤" -> Icons.Filled.Description
        "★" -> Icons.Filled.Star
        "⌖" -> Icons.Filled.LocationOn
        "＋" -> Icons.Filled.Assignment
        "📚" -> Icons.Filled.MenuBook
        "↻" -> Icons.Filled.Refresh
        "→", "›" -> Icons.Filled.ArrowForward
        "⚖️" -> Icons.Filled.Business
        else -> Icons.Filled.Explore
    }
    Icon(vector, contentDescription = when(glyph) { "⌂" -> "Ana Sayfa"; "⌕" -> "Ara"; "♡", "♥" -> "Kaydedilenler"; "♧", "🔔" -> "Bildirimler"; "♙" -> "Profil"; "▣" -> "Takvim"; else -> "KamuPusula" }, modifier = modifier, tint = tint)
}

@Composable
private fun ScreenHeader(title:String,subtitle:String){
    Spacer(Modifier.height(8.dp))
    val glyph = when {
        title.contains("ilan",true) -> "▤"
        title.contains("favori",true) -> "♡"
        title.contains("bildirim",true) -> "♧"
        title.contains("profil",true) -> "♙"
        title.contains("filtre",true) -> "☷"
        title.contains("rehber",true) -> "📚"
        else -> "⌂"
    }
    Row(Modifier.fillMaxWidth(),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
        Surface(color=MaterialTheme.colorScheme.primaryContainer,shape=RoundedCornerShape(15.dp),modifier=Modifier.size(44.dp)){
            Box(contentAlignment=androidx.compose.ui.Alignment.Center){UiGlyph(glyph,Modifier.size(23.dp),MaterialTheme.colorScheme.primary)}
        }
        Column(Modifier.weight(1f)){
            Text(title,style=MaterialTheme.typography.headlineSmall,fontWeight=FontWeight.Bold,color=MaterialTheme.colorScheme.primary)
            Text(subtitle,style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
    Spacer(Modifier.height(16.dp))
}
@Composable
private fun FilterField(label:String,value:String,onChange:(String)->Unit,hint:String){
    Card(Modifier.fillMaxWidth().padding(bottom=8.dp),shape=RoundedCornerShape(16.dp)){
        Column(Modifier.fillMaxWidth().padding(horizontal=14.dp,vertical=9.dp)){
            Text(label,style=MaterialTheme.typography.labelMedium,color=MaterialTheme.colorScheme.primary,fontWeight=FontWeight.Bold)
            OutlinedTextField(value,onChange,modifier=Modifier.fillMaxWidth(),singleLine=true,placeholder={Text(hint)},shape=RoundedCornerShape(12.dp))
        }
    }
}
@Composable
private fun ListingPreviewCard(listing:JobListing,city:String,education:String,department:String,kpssType:String,kpssScore:String,onClick:()->Unit){
    val deadline = (listing.applicationEndDate ?: listing.deadline)?.take(10)
    val daysLeft = remember(deadline) { runCatching { deadline?.let { ChronoUnit.DAYS.between(LocalDate.now(), LocalDate.parse(it)).toInt() } }.getOrNull() }
    val urgencyColor = when {
        daysLeft == null || daysLeft < 0 -> Color(0xFF667085)
        daysLeft == 0 -> Color(0xFFC62828)
        daysLeft <= 3 -> Color(0xFFD96C1B)
        daysLeft <= 7 -> Color(0xFF9A6700)
        else -> Color(0xFF18794E)
    }
    val match = profileMatchPercent(listing,city,education,department,kpssType,kpssScore)

    val context = LocalContext.current
    val localPrefs = remember(context) { context.getSharedPreferences("kamupusula_local", Context.MODE_PRIVATE) }
    var isSaved by remember(listing.id) { mutableStateOf((localPrefs.getStringSet("favorite_ids", emptySet()) ?: emptySet()).contains(listing.id.toString())) }
    val isDarkTheme = MaterialTheme.colorScheme.background == Color(0xFF12161C)
    val badgeBackground = when { daysLeft == null || daysLeft < 0 -> Color(0xFFEEF0F3); daysLeft == 0 -> Color(0xFFFEE4E2); daysLeft <= 3 -> Color(0xFFFFEDD5); daysLeft <= 7 -> Color(0xFFFFF4D6); else -> Color(0xFFE6F4EA) }
    val badgeText = when { daysLeft == null || daysLeft < 0 -> Color(0xFF5B6575); daysLeft == 0 -> Color(0xFFB42318); daysLeft <= 3 -> Color(0xFFA83A06); daysLeft <= 7 -> Color(0xFF8A5A00); else -> Color(0xFF1E6B3A) }
    Card(
        Modifier.fillMaxWidth().padding(bottom=12.dp).clickable(onClick=onClick),
        shape=RoundedCornerShape(16.dp),
        colors=CardDefaults.cardColors(containerColor=MaterialTheme.colorScheme.surface),
        border=androidx.compose.foundation.BorderStroke(1.dp,MaterialTheme.colorScheme.outline),
        elevation=CardDefaults.cardElevation(defaultElevation=0.dp)
    ){
        Column(Modifier.fillMaxWidth().padding(16.dp),verticalArrangement=Arrangement.spacedBy(12.dp)){
            Row(verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){
                Surface(color=MaterialTheme.colorScheme.primaryContainer,shape=RoundedCornerShape(8.dp),modifier=Modifier.size(32.dp)){
                    Box(contentAlignment=androidx.compose.ui.Alignment.Center){Text(institutionInitials(listing.institution),fontWeight=FontWeight.ExtraBold,color=Color(0xFF1F3A5F),style=MaterialTheme.typography.titleMedium)}
                }
                Spacer(Modifier.width(11.dp))
                Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(2.dp)){
                    Text(listing.institution,style=MaterialTheme.typography.labelMedium,fontWeight=FontWeight.Bold,maxLines=2,color=Color(0xFF526174))
                    Text(listing.recruitmentType?.takeIf{it.isNotBlank()} ?: "Kamu personel alımı",style=MaterialTheme.typography.labelSmall,color=Color(0xFF667085))
                }
                IconButton(onClick={
                    val updated=(localPrefs.getStringSet("favorite_ids", emptySet()) ?: emptySet()).toMutableSet()
                    if(isSaved) updated.remove(listing.id.toString()) else updated.add(listing.id.toString())
                    localPrefs.edit().putStringSet("favorite_ids",updated).apply(); isSaved=!isSaved
                },modifier=Modifier.size(48.dp)) { Text(if(isSaved) "♥" else "♡",color=if(isSaved) Color(0xFF1FB5A8) else MaterialTheme.colorScheme.onSurfaceVariant,style=MaterialTheme.typography.headlineSmall) }
                match?.let{
                    Surface(color=if(isDarkTheme) Color(0xFF173B38) else Color(0xFFE6F4EA),shape=RoundedCornerShape(50.dp)){
                        Text("%$it uygun",Modifier.padding(horizontal=9.dp,vertical=6.dp),color=Color(0xFF1E8E3E),style=MaterialTheme.typography.labelSmall,fontWeight=FontWeight.Bold)
                    }
                }
            }
            Text(listing.title,style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.SemiBold,color=MaterialTheme.colorScheme.onSurface,lineHeight=24.sp,maxLines=2)
            Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(7.dp),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){
                Surface(color=MaterialTheme.colorScheme.surfaceVariant,shape=RoundedCornerShape(9.dp)){
                    Row(Modifier.padding(horizontal=9.dp,vertical=7.dp),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){
                        Icon(Icons.Filled.LocationOn,null,tint=MaterialTheme.colorScheme.primary,modifier=Modifier.size(14.dp))
                        Spacer(Modifier.width(5.dp))
                        Text(listing.city?.takeIf{it.isNotBlank()} ?: "Şehir belirtilmedi",style=MaterialTheme.typography.labelSmall,color=MaterialTheme.colorScheme.onSurfaceVariant,maxLines=1)
                    }
                }
                Surface(color=MaterialTheme.colorScheme.surfaceVariant,shape=RoundedCornerShape(9.dp)){
                    Text(listing.vacancyCount?.let{"$it kadro"} ?: listing.recruitmentType?.takeIf{it.isNotBlank()} ?: "Kamu ilanı",Modifier.padding(horizontal=9.dp,vertical=7.dp),style=MaterialTheme.typography.labelSmall,color=MaterialTheme.colorScheme.onSurfaceVariant,maxLines=1)
                }
            }
            androidx.compose.foundation.layout.Box(Modifier.fillMaxWidth().height(1.dp).background(MaterialTheme.colorScheme.outline))
            Row(Modifier.fillMaxWidth(),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){
                Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(3.dp)){
                    Text("Son başvuru",style=MaterialTheme.typography.labelSmall,color=MaterialTheme.colorScheme.onSurfaceVariant,fontWeight=FontWeight.SemiBold)
                    Text(deadline ?: "Tarih belirtilmedi",style=MaterialTheme.typography.labelLarge,color=MaterialTheme.colorScheme.onSurface,fontWeight=FontWeight.SemiBold)
                }
                Surface(color=if(isDarkTheme) badgeBackground.copy(alpha=.20f) else badgeBackground,shape=RoundedCornerShape(8.dp)){
                    Row(Modifier.padding(horizontal=8.dp,vertical=4.dp),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(6.dp)){
                        Box(Modifier.size(7.dp).clip(RoundedCornerShape(50.dp)).background(badgeText))
                        Text(when { daysLeft==null || daysLeft<0 -> "Süresi doldu"; daysLeft==0 -> "Bugün son gün"; daysLeft<=3 -> "Son $daysLeft gün"; else -> "Son $daysLeft gün" },style=MaterialTheme.typography.labelSmall,color=if(isDarkTheme) Color(0xFFFFB4AB) else badgeText,fontWeight=FontWeight.SemiBold)
                    }
                }
                Spacer(Modifier.width(8.dp))
                Text("İncele  →",color=MaterialTheme.colorScheme.primary,fontWeight=FontWeight.SemiBold,style=MaterialTheme.typography.labelMedium)
            }
        }
    }
}

private fun buildProfileJson(birthDate: String, education: String, department: String, kpssType: String, kpssYear: String, kpssScore: String): JSONObject {
    val profile = JSONObject()
    if (birthDate.isNotBlank()) profile.put("birth_date", birthDate.trim())
    if (education.isNotBlank()) profile.put("education_level", education.trim())
    if (department.isNotBlank()) profile.put("department", department.trim())
    if (kpssType.isNotBlank() && kpssYear.isNotBlank() && kpssScore.isNotBlank()) {
        val score = JSONObject()
        if (kpssType.isNotBlank()) score.put("score_type", kpssType.trim())
        if (kpssYear.isNotBlank()) score.put("exam_year", kpssYear.trim().toIntOrNull() ?: -1)
        if (kpssScore.isNotBlank()) score.put("score", kpssScore.trim().replace(',', '.').toDoubleOrNull() ?: -1.0)
        profile.put("kpss_scores", JSONArray().put(score))
    }
    return profile
}

private fun institutionInitials(name: String): String =
    name.split(" ").filter { it.isNotBlank() }.take(2).mapNotNull { it.firstOrNull()?.uppercaseChar() }.joinToString("").take(2).ifBlank { "KP" }

private fun profileMatchPercent(listing: JobListing, city: String, education: String, department: String, kpssType: String, kpssScore: String): Int? {
    val checks = mutableListOf<Boolean>()
    if (city.isNotBlank()) checks += !listing.city.isNullOrBlank() && listing.city.contains(city.trim(), ignoreCase = true)
    if (education.isNotBlank()) checks += listing.allowedEducation.any { it.equals(education.trim(), ignoreCase = true) }
    if (department.isNotBlank()) checks += listing.allowedDepartments.any { it.equals(department.trim(), ignoreCase = true) }
    if (kpssType.isNotBlank()) {
        val declared = explicitKpssTypes(listing)
        checks += declared.isEmpty() || normalizeKpssType(kpssType) in declared
    }
    if (kpssScore.isNotBlank()) {
        val score = kpssScore.replace(',', '.').toDoubleOrNull()
        val minimum = explicitMinimumKpss(listing, kpssType)
        checks += score != null && (minimum == null || score >= minimum)
    }
    return if (checks.isEmpty()) null else (checks.count { it }.toDouble() / checks.size * 100).toInt()
}

@Composable
private fun ListingDetailPage(listing: JobListing, profile: JSONObject, localPrefs: android.content.SharedPreferences, onBack: () -> Unit) {
    val context = LocalContext.current
    var result by remember(listing.id) { mutableStateOf<EligibilityResult?>(null) }
    var error by remember(listing.id) { mutableStateOf<String?>(null) }
    var loading by remember(listing.id) { mutableStateOf(true) }
    LaunchedEffect(listing.id, profile.toString()) {
        loading = true
        val checked = checkEligibility(listing.id, profile)
        checked.onSuccess { result = it }.onFailure { error = it.localizedMessage ?: "Uygunluk kontrol edilemedi." }
        loading = false
    }
    BackHandler(onBack = onBack)
    var fullTextVisible by remember(listing.id) { mutableStateOf(false) }
    var detailSection by remember(listing.id) { mutableStateOf("Özet") }
    var checkedDocuments by remember(listing.id) { mutableStateOf(setOf<String>()) }
    var glossaryTerm by remember(listing.id) { mutableStateOf<String?>(null) }
    val tts = remember(context) { TextToSpeech(context) { } }
    DisposableEffect(tts) { onDispose { tts.stop(); tts.shutdown() } }
    val sourceText = listing.aiReadableContent ?: listing.description
    val deadline = listing.applicationEndDate ?: listing.deadline
    val exam = listing.examType ?: when {
        sourceText.contains("sözlü sınav", true) -> "Sözlü sınav"
        sourceText.contains("yazılı sınav", true) -> "Yazılı sınav"
        sourceText.contains("uygulamalı sınav", true) -> "Uygulamalı sınav"
        sourceText.contains("mülakat", true) || sourceText.contains("görüşme", true) -> "Görüşme / mülakat"
        else -> "Resmî ilanda"
    }
    val score = listing.scoreRequirement ?: extractListingField(sourceText, listOf("puan şartı", "kpss puan şartı", "kpss şartı")) ?: when {
        listing.minKpssScore != null -> "KPSS en az ${listing.minKpssScore}"
        listOf("puan şartı yok", "kpss şartı aranmayacaktır", "kpss puanı şartı aranmaz", "kpss puan şartı bulunmamaktadır")
            .any { sourceText.contains(it, true) } -> "Puan şartı yok"
        else -> "Resmî ilanda"
    }

    val applicationPlace = listing.applicationPlace ?: extractListingField(sourceText, listOf("başvuru yeri", "başvurunun yapılacağı yer", "başvuruların yapılacağı yer"))
        ?: "Resmî ilanda"
    val trackerKey = "application_status_${listing.id}"
    var applicationStatus by remember(listing.id) { mutableStateOf(localPrefs.getString(trackerKey, "Takip edilmiyor") ?: "Takip edilmiyor") }
    var showApplicationStatus by remember(listing.id) { mutableStateOf(false) }
    val trackerStatuses = listOf("Takip edilmiyor", "Başvuruldu", "Sınav aşamasında", "Mülakata çağrıldım", "Sonuç bekleniyor", "Kabul edildi", "Reddedildi")
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp, vertical = 10.dp).semantics { contentDescription = "İlan detayları. Kurum: " + listing.institution + ". Pozisyon: " + listing.title },
        verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            TextButton(onClick = onBack) { Text("← İlanlara dön") }
            Text("İlan detayı", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
        }
        Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),horizontalArrangement=Arrangement.spacedBy(8.dp)){listOf("Özet","Şartlar","Belgeler","Tarihler","Tam metin").forEach{section->FilterChip(selected=detailSection==section,onClick={detailSection=section},label={Text(section)})}}
        if(detailSection=="Özet" || detailSection=="Şartlar") {
        Card(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(18.dp)) {
            Column(Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text("Başvuru takibim", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Row(Modifier.fillMaxWidth(), verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text(applicationStatus, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.primary)
                        Text("Bu durum yalnızca cihazınızda saklanır.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    OutlinedButton(onClick={showApplicationStatus=true}) { Text("Durumu değiştir") }
                }
                if (deadline != null) {
                    OutlinedButton(onClick={
                        val now = Calendar.getInstance()
                        DatePickerDialog(context, { _, year, month, day ->
                            val chosen = Calendar.getInstance().apply {
                                set(Calendar.YEAR, year); set(Calendar.MONTH, month); set(Calendar.DAY_OF_MONTH, day)
                                set(Calendar.HOUR_OF_DAY, 9); set(Calendar.MINUTE, 0); set(Calendar.SECOND, 0)
                            }
                            TimePickerDialog(context, { _, hour, minute ->
                                chosen.set(Calendar.HOUR_OF_DAY, hour); chosen.set(Calendar.MINUTE, minute)
                                if (chosen.timeInMillis > System.currentTimeMillis()) {
                                    if (Build.VERSION.SDK_INT >= 33 &&
                                        context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                                        (context as? Activity)?.requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 7402)
                                        Toast.makeText(context, "Bildirim iznini verin, ardından hatırlatıcıyı yeniden kurun.", Toast.LENGTH_LONG).show()
                                    } else {
                                        scheduleListingReminder(context, listing.id, listing.title, chosen.timeInMillis)
                                        Toast.makeText(context, "Hatırlatma planlandı.", Toast.LENGTH_SHORT).show()
                                    }
                                } else Toast.makeText(context, "Gelecekte bir saat seçin.", Toast.LENGTH_SHORT).show()
                            }, 9, 0, true).show()
                        }, now.get(Calendar.YEAR), now.get(Calendar.MONTH), now.get(Calendar.DAY_OF_MONTH)).apply {
                            datePicker.minDate = System.currentTimeMillis()
                        }.show()
                    }, modifier=Modifier.fillMaxWidth()) { Text("◷ Başvuru için hatırlatıcı kur") }
                }
            }
        }
        if (showApplicationStatus) {
            AlertDialog(
                onDismissRequest={showApplicationStatus=false},
                title={Text("Başvuru durumunu seçin")},
                text={
                    Column(verticalArrangement=Arrangement.spacedBy(4.dp)) {
                        trackerStatuses.forEach { status ->
                            TextButton(onClick={
                                applicationStatus=status
                                localPrefs.edit().putString(trackerKey,status).apply()
                                showApplicationStatus=false
                            }, modifier=Modifier.fillMaxWidth()) {
                                Text(if(applicationStatus==status) "✓ $status" else status, modifier=Modifier.fillMaxWidth())
                            }
                        }
                    }
                },
                confirmButton={TextButton(onClick={showApplicationStatus=false}){Text("Kapat")}}
            )
        }
        Card(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(22.dp)) {
            Column(Modifier.fillMaxWidth().padding(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text(listing.institution, style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold)
                Text(listing.title, style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.ExtraBold, color = MaterialTheme.colorScheme.onSurface)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                    listing.recruitmentType?.let { DetailTag(it, false) }
                    deadlineCountdown(deadline ?: "")?.let { DetailTag(if (it.contains("bugün")) "Son gün bugün" else it, true) }
                }
                DetailInfoCard("▣", "Son başvuru", deadline?.let { formatDateTurkish(it) } ?: "Resmî ilanda")
                DetailInfoCard("✓", "Kaynak kontrolü", "Son kontrol: ${listing.lastCheckedAt}")
                DetailInfoCard("◷", "Başvuru başlangıcı", listing.applicationStartDate?.let { formatDateTurkish(it) } ?: "Resmî ilanda")
                DetailInfoCard("♟", "Kontenjan", listing.vacancyCount?.let { "$it kişi" } ?: "Resmî ilanda")
                DetailInfoCard("▤", "Sınav türü", exam)
                DetailInfoCard("★", "Puan şartı", score)
                DetailInfoCard("⌖", "Başvuru yeri", applicationPlace)
                listing.city?.let { DetailInfoCard("⌖", "Görev yapılacak yer", it) }
                listing.institutionType?.let { DetailInfoCard("▣", "Kurum türü", it) }
                listing.allowedEducation.takeIf { it.isNotEmpty() }?.let { DetailInfoCard("▤", "Eğitim şartı", it.joinToString(", ")) }
                listing.allowedDepartments.takeIf { it.isNotEmpty() }?.let { DetailInfoCard("▤", "Mezuniyet bölümleri", it.joinToString(", ")) }
                listing.allowedKpssTypes.takeIf { it.isNotEmpty() }?.let { DetailInfoCard("★", "KPSS puan türleri", it.joinToString(", ")) }
                listing.minKpssScore?.let { DetailInfoCard("★", "Asgari KPSS puanı", it.toString()) }
                if (listing.ageMin != null || listing.ageMax != null) DetailInfoCard("♙", "Yaş şartı", listOfNotNull(listing.ageMin?.let { "En az $it" }, listing.ageMax?.let { "En fazla $it" }, listing.ageAsOf?.let { "Hesaplama tarihi: $it" }).joinToString(" · "))
                val criteria = extractEvaluationCriteria(sourceText)
                if (criteria.isNotEmpty()) {
                    Text("Değerlendirme puanlaması", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    criteria.forEach { DetailInfoCard("★", it.substringBefore("："), it.substringAfter("：")) }
                }
            }
        }
        }
        if(detailSection=="Özet" || detailSection=="Şartlar") {
        Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer)) {
            Column(Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text("Uygunluk ön değerlendirmesi", fontWeight = FontWeight.Bold)
                val label = when {
                    loading -> "Kontrol ediliyor…"
                    result?.status == "eligible" -> "✓ Uygun"
                    result?.status == "ineligible" -> "✕ Uygun değil"
                    else -> "⚠ Kontrol şartı gerekli"
                }
                Text(label, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
                result?.reasons?.forEach { Text("• $it") }
                result?.missing?.forEach { Text("Kontrol şartı gerekli: $it") }
                Text(result?.disclaimer ?: "İlan PDF'sindeki şartlar ve kullanıcı profili karşılaştırılır. Resmî ilan metni esastır.",
                    style = MaterialTheme.typography.bodySmall)
            }
        }
        }
        if(detailSection=="Belgeler") {
        Text("İlan belgeleri", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
        listOf("Kimlik fotokopisi","Diploma veya mezuniyet belgesi","KPSS sonuç belgesi","Adli sicil kaydı","Fotoğraf").forEach{doc->Row(Modifier.fillMaxWidth().clickable{checkedDocuments=if(doc in checkedDocuments)checkedDocuments-doc else checkedDocuments+doc}.padding(vertical=7.dp),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){Checkbox(checked=doc in checkedDocuments,onCheckedChange={checked->checkedDocuments=if(checked)checkedDocuments+doc else checkedDocuments-doc});Column(Modifier.weight(1f)){Text(doc,fontWeight=FontWeight.Medium);Text("e-Devlet veya ilgili kurumdan temin edin",style=MaterialTheme.typography.labelSmall,color=MaterialTheme.colorScheme.onSurfaceVariant)}}}
        if (listing.pdfUrl != null) {
            Card(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp)) {
                Row(Modifier.fillMaxWidth().clickable {
                    runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(listing.pdfUrl))) }
                }.padding(14.dp), verticalAlignment = androidx.compose.ui.Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Text("PDF", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.ExtraBold)
                    Column(Modifier.weight(1f)) {
                        Text("Resmî ilan metni (PDF)", fontWeight = FontWeight.Bold)
                        Text("Kaynak: İlan belgesi", color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodySmall)
                    }
                    Text("Aç  ↗", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold)
                }
            }
        } else {
            Text("İlan belgesi bağlantısı kaynakta bulunmuyor.")
        }
        }
        if(detailSection=="Özet" || detailSection=="Şartlar") {
        Text("Kadrolar", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
        if (listing.positionDetails.isNotEmpty()) {
            listing.positionDetails.forEach { detail ->
                Card(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp)) {
                    Column(Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text(detail.substringBefore("\n"), fontWeight = FontWeight.Bold, style = MaterialTheme.typography.titleMedium)
                        val extra = detail.substringAfter("\n", "")
                        if (extra.isNotBlank()) Text(extra, style = MaterialTheme.typography.bodyMedium)
                        Text("Yer: ${listing.city ?: "İlan geneli"}", style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
        } else if (listing.positions.isEmpty()) {
            DetailInfoCard("♟", "Kadro ayrıntısı", "İlan geneli")
        } else {
            listing.positions.forEach { position ->
                Card(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp)) {
                    Column(Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text(position, fontWeight = FontWeight.Bold, style = MaterialTheme.typography.titleMedium)
                        Text("Yer: ${listing.city ?: "İlan geneli"}", style = MaterialTheme.typography.bodyMedium)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            DetailTag(listing.vacancyCount?.let { "$it kişi" } ?: "Kontenjan: ilanda belirtilmemiş", false)
                            DetailTag(exam, false)
                        }
                    }
                }
            }
        }
        listing.applicationMethod?.takeIf { !it.startsWith("https://", true) }?.let {
            Text("Başvuru yöntemi", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
            DetailInfoCard("✎", "Başvuru yöntemi", it)
        }
        }
        if(detailSection=="Tarihler") {
        Text("Başvuru süreci", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
        ApplicationTimeline(listing)
        OutlinedButton(onClick={Toast.makeText(context,"Takvim hatırlatıcısı için ilan tarihini seçin.",Toast.LENGTH_SHORT).show()},modifier=Modifier.fillMaxWidth().heightIn(min=48.dp)){Text("Takvime ekle")}
        }
        if(detailSection=="Özet" || detailSection=="Tam metin") {
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(8.dp)) {
            OutlinedButton(onClick={
                val spoken = listing.institution + ". " + listing.title + ". Son başvuru: " + (deadline ?: "belirtilmemiş") + ". " + sourceText.take(1600)
                tts.language = Locale("tr","TR")
                tts.speak(spoken,TextToSpeech.QUEUE_FLUSH,null,"kamupusula_listing_" + listing.id)
            },modifier=Modifier.weight(1f).heightIn(min=52.dp)){Text("🔊 İlanı sesli oku")}
            OutlinedButton(onClick={fullTextVisible=!fullTextVisible},modifier=Modifier.weight(1f).heightIn(min=52.dp)){Text(if(fullTextVisible) "Özeti göster" else "Tam metni gör")}
        }
        Text("İlan özeti", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
        if(fullTextVisible) ListingDescription(sourceText) else Text(sourceText.replace(Regex("""<[^>]+>""")," ").replace(Regex("""\s+""")," ").trim(),maxLines=5,style=MaterialTheme.typography.bodyMedium,lineHeight=MaterialTheme.typography.bodyLarge.lineHeight)
        Row(horizontalArrangement=Arrangement.spacedBy(8.dp),verticalAlignment=androidx.compose.ui.Alignment.CenterVertically) {
            listOf("KPSS P3","Sözleşmeli personel","4/B").forEach { term -> AssistChip(onClick={glossaryTerm=term},label={Text(term)}) }
        }
        glossaryTerm?.let { term ->
            val explanation=when(term) {
                "KPSS P3" -> "Lisans düzeyindeki KPSS Genel Yetenek-Genel Kültür puan türüdür. İlanın kabul ettiği puan türü ayrıca kontrol edilmelidir."
                "Sözleşmeli personel" -> "Kamu kurumunda mevzuat ve sözleşme koşullarıyla istihdam edilen personeldir. Ücret, süre ve haklar ilgili ilanda belirtilir."
                else -> "657 sayılı Kanun'un 4/B maddesi kapsamındaki sözleşmeli personel statüsüdür. İlanın özel şartları ve güncel mevzuat esas alınır."
            }
            AlertDialog(onDismissRequest={glossaryTerm=null},title={Text(term)},text={Text(explanation)},confirmButton={TextButton(onClick={glossaryTerm=null}){Text("Anladım")}})
        }
        }
        Text("Başvuruyu yalnızca resmî kurum bağlantısından yapın. Ödeme isteyen şüpheli ilanlara dikkat edin.",
            color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
        listing.applicationMethod?.takeIf { raw ->
            runCatching { Uri.parse(raw).let { it.scheme == "https" && !it.host.isNullOrBlank() } }.getOrDefault(false)
        }?.let { applicationUrl ->
            Button(
                onClick = {
                    runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(applicationUrl))) }
                        .onFailure { Toast.makeText(context, "Başvuru bağlantısı açılamadı.", Toast.LENGTH_SHORT).show() }
                },
                modifier = Modifier.fillMaxWidth().heightIn(min = 54.dp),
                shape = RoundedCornerShape(14.dp)
            ) {
                Text("Başvuruya Git  ↗", fontWeight = FontWeight.Bold)
            }
            Text("Başvuru adresi kaynak ilan sayfasından çıkarılmıştır. Başvuru koşullarını resmî ilanda tekrar kontrol edin.",
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        } ?: Text("Bu ilan için doğrulanmış doğrudan başvuru bağlantısı bulunamadı. Kaynak ilanı inceleyin.",
            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text("Resmî kurum kaynakları", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
        if (listing.officialSourceLinks.isNotEmpty()) {
            listing.officialSourceLinks.forEach { official ->
                OutlinedButton(
                    onClick = {
                        runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(official.url))) }
                            .onFailure { Toast.makeText(context, "Resmî kaynak bağlantısı açılamadı.", Toast.LENGTH_SHORT).show() }
                    },
                    modifier = Modifier.fillMaxWidth().heightIn(min = 50.dp)
                ) {
                    Text(official.name + " · Resmî duyuruyu aç ↗")
                }
            }
        } else {
            Text(
                "Bu ilan için doğrudan resmî kurum bağlantısı sistemde bulunamadı. Başvuru yapmadan önce ilgili kurumun kendi internet sitesindeki güncel duyuruyu doğrulayın.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.error
            )
        }
        val sourceIsOfficial = isOfficialGovernmentSource(listing.sourceUrl)
        if (listing.sourceUrl.isNotBlank()) {
            OutlinedButton(
                onClick = {
                    runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(listing.sourceUrl))) }
                        .onFailure { Toast.makeText(context, "Kaynak bağlantısı açılamadı.", Toast.LENGTH_SHORT).show() }
                },
                modifier = Modifier.fillMaxWidth().heightIn(min = 50.dp)
            ) {
                Text(if (sourceIsOfficial) "İlanın resmî kaynak sayfasını aç ↗" else "İlanın keşif kaynağını aç (resmî değildir) ↗")
            }
        }
        val key = listing.id.toString()
        val favorites = localPrefs.getStringSet("favorite_ids", emptySet()) ?: emptySet()
        val favorite = favorites.contains(key)
        val appliedIds = localPrefs.getStringSet("applied_ids", emptySet()) ?: emptySet()
        val waitingIds = localPrefs.getStringSet("waiting_ids", emptySet()) ?: emptySet()
        OutlinedButton(onClick = {
            val updated = favorites.toMutableSet()
            if (favorite) updated.remove(key) else updated.add(key)
            localPrefs.edit().putStringSet("favorite_ids", updated).apply()
        }, modifier = Modifier.fillMaxWidth().heightIn(min=48.dp)) { Text(if (favorite) "Kaydedilenlerden çıkar" else "İlanı kaydet") }
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(8.dp)){
            OutlinedButton(onClick={val updated=appliedIds.toMutableSet();if(key in updated)updated.remove(key) else updated.add(key);localPrefs.edit().putStringSet("applied_ids",updated).apply()},modifier=Modifier.weight(1f).heightIn(min=48.dp)){Text(if(key in appliedIds) "Başvurdum ✓" else "Başvurdum")}
            OutlinedButton(onClick={val updated=waitingIds.toMutableSet();if(key in updated)updated.remove(key) else updated.add(key);localPrefs.edit().putStringSet("waiting_ids",updated).apply()},modifier=Modifier.weight(1f).heightIn(min=48.dp)){Text(if(key in waitingIds) "Sonuç bekliyorum ✓" else "Sonuç bekliyorum")}
        }
        Spacer(Modifier.height(24.dp))
    }
}


private fun extractEvaluationCriteria(text: String): List<String> {
    val labels = listOf(
        "KPSS Puanı" to Regex("(?i)KPSS\\s*Puanı\\s*[*]*\\s*(\\d{1,3})"),
        "YDS Puanı" to Regex("(?i)YDS\\s*Puanı\\s*[*]*\\s*(\\d{1,3})"),
        "Yüksek lisans" to Regex("(?i)Yüksek\\s*Lisans\\s*[*]*\\s*(\\d{1,3})"),
        "Doktora" to Regex("(?i)Doktora\\s*[*]*\\s*(\\d{1,3})"),
        "İkinci yabancı dil" to Regex("(?i)İkinci\\s*Yabancı\\s*Dil\\s*Bilgisi\\s*[*]*\\s*(\\d{1,3})")
    )
    return labels.mapNotNull { (label, pattern) ->
        pattern.find(text)?.groupValues?.getOrNull(1)?.let { "$label：%$it" }
    }
}

private fun extractListingField(text: String, labels: List<String>): String? {
    val lines = text.split(Regex("""[\n|]+""")).map { it.trim() }.filter { it.isNotBlank() }
    for (line in lines) {
        val normalized = line.lowercase()
        val label = labels.firstOrNull { normalized.startsWith(it) } ?: continue
        val value = line.substringAfter(':', "").trim().ifBlank { line.removePrefix(label).trim(' ', ':', '-') }
        if (value.isNotBlank()) return value
    }
    return null
}


@Composable
private fun ApplicationTimeline(listing: JobListing) {
    val stages = listOf(
        "İlan" to listing.announcementStartDate,
        "Başvuru" to listing.applicationStartDate,
        "Son gün" to (listing.applicationEndDate ?: listing.deadline)
    )
    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(6.dp)) {
        stages.forEach { stage ->
            Column(Modifier.weight(1f),horizontalAlignment=androidx.compose.ui.Alignment.CenterHorizontally) {
                Surface(color=if(stage.second.isNullOrBlank()) MaterialTheme.colorScheme.surfaceVariant else MaterialTheme.colorScheme.secondaryContainer,shape=RoundedCornerShape(50),modifier=Modifier.size(30.dp)) {
                    Box(contentAlignment=androidx.compose.ui.Alignment.Center){Text(if(stage.second.isNullOrBlank()) "•" else "✓",fontWeight=FontWeight.Bold,color=if(stage.second.isNullOrBlank()) MaterialTheme.colorScheme.onSurfaceVariant else MaterialTheme.colorScheme.onSecondaryContainer)}
                }
                Text(stage.first,fontWeight=FontWeight.Bold,style=MaterialTheme.typography.labelSmall)
                Text(stage.second?.let(::formatDateTurkish) ?: "Belirtilmemiş",style=MaterialTheme.typography.labelSmall,color=MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
private fun DetailTag(text: String, warning: Boolean) {
    Surface(
        color = if (warning) MaterialTheme.colorScheme.errorContainer else MaterialTheme.colorScheme.secondaryContainer,
        shape = RoundedCornerShape(50),
        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
    ) {
        Text(text, modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp),
            color = if (warning) MaterialTheme.colorScheme.onErrorContainer else MaterialTheme.colorScheme.onSecondaryContainer,
            style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold)
    }
}

@Composable
private fun DetailInfoCard(icon: String, label: String, value: String) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(17.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant),
        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp)
    ) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 12.dp),
            verticalAlignment = androidx.compose.ui.Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(14.dp)) {
            UiGlyph(icon,Modifier.size(25.dp),MaterialTheme.colorScheme.primary)
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(label, color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.Medium)
                Text(value, color = MaterialTheme.colorScheme.onSurface, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            }
        }
    }
}

private fun formatDateTurkish(value: String): String {
    val date = runCatching { LocalDate.parse(value.take(10)) }.getOrNull() ?: return value
    val months = listOf("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")
    return "${date.dayOfMonth} ${months[date.monthValue - 1]} ${date.year}"
}

@Composable
private fun ListingDescription(rawDescription: String) {
    val paragraphs = remember(rawDescription) {
        // API metnindeki kaçışlı satır sonlarını ve HTML biçimlendirmesini gerçek metne dönüştür.
        val decoded = runCatching {
            Html.fromHtml(
                rawDescription
                    .replace("\\r\\n", "\\n")
                    .replace("\\n", "\n")
                    .replace("\\r", "\n")
                    .replace(Regex("(?i)<br\\s*/?>|</p>|</div>|</li>|</tr>|</h[1-6]>"), "\n")
                    .replace(Regex("(?i)<li[^>]*>"), "• "),
                Html.FROM_HTML_MODE_LEGACY
            ).toString()
        }.getOrDefault(rawDescription)
        decoded
            .replace('\u00A0', ' ')
            .replace(Regex("[\\t ]+"), " ")
            .replace(Regex(" *\\n *"), "\n")
            .replace(Regex("\\n{3,}"), "\n\n")
            .split(Regex("\\n\\s*\\n|\\n"))
            .map { it.trim().trim('•', ' ') }
            .filter { it.length > 2 }
            .filterNot {
                val normalized = it.lowercase()
                normalized.startsWith("ilan türü:") ||
                    normalized.startsWith("son başvuru:") ||
                    normalized.startsWith("kontenjan:")
            }
            .distinct()
            .take(160)
    }
    if (paragraphs.isEmpty()) {
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)
        ) {
            Text(
                "İlanın ayrıntılı metni henüz çıkarılamadı. Resmî ilanı ve PDF belgesini inceleyin.",
                modifier = Modifier.padding(16.dp),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
        return
    }
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        paragraphs.forEach { paragraph ->
            val separator = paragraph.indexOf(':')
            val isLabel = separator in 2..48 && separator < paragraph.length - 1
            val isBullet = paragraph.startsWith("•") || paragraph.startsWith("▪") || paragraph.startsWith("–")
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(14.dp),
                colors = CardDefaults.cardColors(
                    containerColor = if (isLabel) MaterialTheme.colorScheme.surfaceVariant else MaterialTheme.colorScheme.surface
                ),
                border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                elevation = CardDefaults.cardElevation(defaultElevation = 0.dp)
            ) {
                if (isLabel) {
                    Column(
                        modifier = Modifier.fillMaxWidth().padding(horizontal = 15.dp, vertical = 12.dp),
                        verticalArrangement = Arrangement.spacedBy(5.dp)
                    ) {
                        Text(
                            paragraph.substring(0, separator).trim(),
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.primary,
                            style = MaterialTheme.typography.labelLarge
                        )
                        Text(
                            paragraph.substring(separator + 1).trim(),
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                            lineHeight = MaterialTheme.typography.bodyMedium.lineHeight
                        )
                    }
                } else {
                    Row(
                        modifier = Modifier.fillMaxWidth().padding(horizontal = 15.dp, vertical = 12.dp),
                        horizontalArrangement = Arrangement.spacedBy(9.dp),
                        verticalAlignment = androidx.compose.ui.Alignment.Top
                    ) {
                        if (isBullet) {
                            Text("•", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold)
                        }
                        Text(
                            paragraph.removePrefix("•").removePrefix("▪").removePrefix("–").trim(),
                            modifier = Modifier.weight(1f),
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                            lineHeight = MaterialTheme.typography.bodyMedium.lineHeight
                        )
                    }
                }
            }
        }
    }
}


@Composable
private fun InfoPanel(title: String, message: String, action: (() -> Unit)? = null) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
            Spacer(Modifier.height(6.dp)); Text(message)
            action?.let { TextButton(onClick = it) { Text("Tekrar dene") } }
        }
    }
}


private fun deadlineCountdown(value: String): String? {
    return try {
        val date = LocalDate.parse(value.take(10))
        val days = ChronoUnit.DAYS.between(LocalDate.now(), date)
        when {
            days < 0 -> "Başvuru süresi ${-days} gün önce sona erdi"
            days == 0L -> "Son başvuru bugün"
            days == 1L -> "Son başvuruya 1 gün kaldı"
            else -> "Son başvuruya $days gün kaldı"
        }
    } catch (_: Exception) { null }
}
