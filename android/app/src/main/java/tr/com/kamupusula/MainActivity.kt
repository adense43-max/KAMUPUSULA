package tr.com.kamupusula

import android.os.Bundle
import android.content.Intent
import android.net.Uri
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
import java.util.Calendar
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.time.LocalDate
import java.time.temporal.ChronoUnit

private data class JobListing(
    val id: Int, val institution: String, val title: String, val description: String,
    val deadline: String?, val sourceUrl: String, val lastCheckedAt: String,
    val recruitmentType: String?, val vacancyCount: Int?, val applicationMethod: String?, val pdfUrl: String?,
    val city: String?, val institutionType: String?,
    val allowedEducation: List<String>, val allowedDepartments: List<String>, val allowedKpssTypes: List<String>
)
private data class EligibilityResult(val status: String, val reasons: List<String>, val missing: List<String>, val disclaimer: String)
private sealed interface ListingState {
    data object Loading : ListingState
    data class Loaded(val listings: List<JobListing>) : ListingState
    data class Failed(val message: String) : ListingState
    data object NotConfigured : ListingState
}
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { KamuPusulaApp() }
    }
}

private const val REMINDER_CHANNEL = "kamupusula_reminders"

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

private suspend fun fetchListings(query: String): ListingState = withContext(Dispatchers.IO) {
    val base = apiBase()
    if (base.isBlank()) return@withContext ListingState.NotConfigured
    var connection: HttpURLConnection? = null
    try {
        val encoded = URLEncoder.encode(query.trim(), "UTF-8")
        val suffix = if (encoded.isBlank()) "" else "?q=$encoded"
        connection = (URL("$base/listings$suffix").openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"; connectTimeout = 10000; readTimeout = 15000
            setRequestProperty("Accept", "application/json")
        }
        val code = connection.responseCode
        if (code !in 200..299) return@withContext ListingState.Failed("Sunucu yanıtı: HTTP $code")
        val json = JSONArray(connection.inputStream.bufferedReader().use { it.readText() })
        ListingState.Loaded(buildList {
            for (i in 0 until json.length()) {
                val item = json.getJSONObject(i)
                add(JobListing(item.optInt("id"), item.optString("institution", "Kamu kurumu"),
                    item.optString("title", "Başlıksız ilan"), item.optString("description", ""),
                    item.optString("deadline").takeIf { it.isNotBlank() && it != "null" },
                    item.optString("source_url", ""), item.optString("last_checked_at", ""),
                    item.optString("recruitment_type").takeIf { it.isNotBlank() && it != "null" },
                    item.optInt("vacancy_count").takeIf { it > 0 },
                    item.optString("application_method").takeIf { it.isNotBlank() && it != "null" },
                    item.optString("pdf_url").takeIf { it.isNotBlank() && it != "null" },
                    item.optString("city").takeIf { it.isNotBlank() && it != "null" },
                    item.optString("institution_type").takeIf { it.isNotBlank() && it != "null" },
                    jsonStringList(item.optJSONObject("eligibility_rules"), "education_levels"),
                    jsonStringList(item.optJSONObject("eligibility_rules"), "departments"),
                    jsonStringList(item.optJSONObject("eligibility_rules"), "kpss_score_types")))
            }
        })
    } catch (e: Exception) {
        ListingState.Failed(e.localizedMessage ?: "Bağlantı kurulamadı.")
    } finally { connection?.disconnect() }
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
    var darkMode by remember { mutableStateOf(false) }
    var searchText by remember { mutableStateOf("") }
    val localPrefs = remember { context.getSharedPreferences("kamupusula_local", android.content.Context.MODE_PRIVATE) }
    var profileCity by remember { mutableStateOf(localPrefs.getString("profile_city", "") ?: "") }
    var cityFilter by remember { mutableStateOf(localPrefs.getString("profile_city", "") ?: "") }
    var institutionFilter by remember { mutableStateOf(localPrefs.getString("institution_filter", "") ?: "") }
    var profileEducation by remember { mutableStateOf(localPrefs.getString("profile_education", "") ?: "") }
    var profileDepartment by remember { mutableStateOf(localPrefs.getString("profile_department", "") ?: "") }
    var profileKpssType by remember { mutableStateOf(localPrefs.getString("profile_kpss_type", "") ?: "") }
    var refreshKey by remember { mutableIntStateOf(0) }
    var selected by remember { mutableStateOf<JobListing?>(null) }
    var birthDate by remember { mutableStateOf("") }
    var education by remember { mutableStateOf("") }
    var department by remember { mutableStateOf("") }
    var kpssType by remember { mutableStateOf("") }
    var kpssYear by remember { mutableStateOf("") }
    var kpssScore by remember { mutableStateOf("") }
    var result by remember { mutableStateOf<EligibilityResult?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var evaluating by remember { mutableStateOf(false) }
    var showClearConfirm by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val state by produceState<ListingState>(ListingState.Loading, searchText, refreshKey) {
        value = ListingState.Loading
        value = fetchListings(searchText)
    }
    MaterialTheme(colorScheme = if (darkMode) darkColorScheme() else lightColorScheme()) {
        Scaffold { padding ->
            Column(Modifier.fillMaxSize().padding(padding).padding(20.dp)) {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("KamuPusula", style = MaterialTheme.typography.headlineLarge, fontWeight = FontWeight.Bold)
                    Row {
                        TextButton(onClick = { showClearConfirm = true }) { Text("Verilerimi sil") }
                        TextButton(onClick = { darkMode = !darkMode }) { Text(if (darkMode) "Açık tema" else "Koyu tema") }
                    }
                }
                Text("Kamu personeli ilanlarını tek yerde takip et")
                Text("Güvenlik: Başvuru yalnızca kurumun resmî sitesinden yapılır. Para isteyen ilanlara dikkat edin.",
                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                Spacer(Modifier.height(16.dp))
                OutlinedTextField(searchText, { searchText = it }, modifier = Modifier.fillMaxWidth(),
                    singleLine = true, label = { Text("İlan veya kurum ara") })
                Text("Kişisel filtre profilin", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                OutlinedTextField(cityFilter, { cityFilter = it }, modifier = Modifier.fillMaxWidth(),
                    singleLine = true, label = { Text("Şehir (örn. İstanbul)") })
                OutlinedTextField(institutionFilter, { institutionFilter = it }, modifier = Modifier.fillMaxWidth(),
                    singleLine = true, label = { Text("Kurum türü (Belediye, Üniversite…)") })
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(profileEducation, { profileEducation = it }, modifier = Modifier.weight(1f),
                        singleLine = true, label = { Text("Eğitim") })
                    OutlinedTextField(profileKpssType, { profileKpssType = it }, modifier = Modifier.weight(1f),
                        singleLine = true, label = { Text("KPSS türü") })
                }
                OutlinedTextField(profileDepartment, { profileDepartment = it }, modifier = Modifier.fillMaxWidth(),
                    singleLine = true, label = { Text("Bölüm") })
                Button(onClick = {
                    localPrefs.edit().putString("profile_city", cityFilter.trim())
                        .putString("institution_filter", institutionFilter.trim())
                        .putString("profile_education", profileEducation.trim())
                        .putString("profile_department", profileDepartment.trim())
                        .putString("profile_kpss_type", profileKpssType.trim()).apply()
                    profileCity = cityFilter.trim()
                    refreshKey++
                }, modifier = Modifier.fillMaxWidth()) { Text("Profilimi kaydet ve filtrele") }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("Yayımlanmış ilanlar", style = MaterialTheme.typography.titleLarge)
                    TextButton(onClick = { refreshKey++ }) { Text("Yenile") }
                }
                when (val current = state) {
                    ListingState.Loading -> { LinearProgressIndicator(Modifier.fillMaxWidth()); Text("İlanlar yükleniyor…") }
                    ListingState.NotConfigured -> InfoPanel("Sunucu bağlantısı henüz ayarlanmadı",
                        "API adresi tanımlandığında onaylanmış gerçek ilanlar burada listelenecek. Örnek ilan gösterilmiyor.")
                    is ListingState.Failed -> InfoPanel("İlanlar alınamadı", current.message) { refreshKey++ }
                    is ListingState.Loaded -> {
                        val filtered = current.listings.filter { item ->
                            (cityFilter.isBlank() || item.city.isNullOrBlank() || item.city.contains(cityFilter.trim(), ignoreCase = true)) &&
                            (institutionFilter.isBlank() || item.institutionType.isNullOrBlank() || item.institutionType.contains(institutionFilter.trim(), ignoreCase = true)) &&
                            (profileEducation.isBlank() || item.allowedEducation.isEmpty() || item.allowedEducation.any { it.equals(profileEducation.trim(), ignoreCase = true) }) &&
                            (profileDepartment.isBlank() || item.allowedDepartments.isEmpty() || item.allowedDepartments.any { it.equals(profileDepartment.trim(), ignoreCase = true) }) &&
                            (profileKpssType.isBlank() || item.allowedKpssTypes.isEmpty() || item.allowedKpssTypes.any { it.equals(profileKpssType.trim(), ignoreCase = true) })
                        }
                        if (filtered.isEmpty()) {
                            InfoPanel("Bu filtrelerle ilan bulunamadı", "Şehir veya kurum türü filtresini değiştirebilir ya da daha sonra yenileyebilirsin.")
                        } else {
                            Text("${filtered.size} ilan bulundu", style = MaterialTheme.typography.labelMedium)
                            LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            items(filtered, key = { it.id }) { listing ->
                                Card(Modifier.fillMaxWidth().clickable {
                                    selected = listing; result = null; error = null
                                }) {
                                    Column(Modifier.padding(16.dp)) {
                                        Text(listing.institution, style = MaterialTheme.typography.labelLarge)
                                        Text(listing.title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                                        listing.deadline?.let {
                                            Text("Son başvuru: $it", style = MaterialTheme.typography.bodySmall)
                                            deadlineCountdown(it)?.let { remaining ->
                                                Text(remaining, style = MaterialTheme.typography.labelMedium,
                                                    color = if (remaining.contains("sona erdi")) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.primary)
                                            }
                                        }
                                        if (listing.lastCheckedAt.isNotBlank()) Text("Son kontrol: ${listing.lastCheckedAt}", style = MaterialTheme.typography.bodySmall)
                                    }
                                }
                            }
                        }
                        }
                    }
                }
            }
        }
        if (showClearConfirm) {
            AlertDialog(
                onDismissRequest = { showClearConfirm = false },
                title = { Text("Telefondaki veriler silinsin mi?") },
                text = { Text("Kaydedilmiş filtre profilin, favorilerin, başvuru işaretlerin ve notların bu cihazdan silinir. Bu işlem geri alınamaz.") },
                confirmButton = {
                    TextButton(onClick = {
                        localPrefs.edit().clear().apply()
                        cityFilter = ""; institutionFilter = ""; profileEducation = ""
                        profileDepartment = ""; profileKpssType = ""; profileCity = ""
                        showClearConfirm = false
                        refreshKey++
                        Toast.makeText(context, "Bu cihazdaki KamuPusula verileri silindi.", Toast.LENGTH_LONG).show()
                    }) { Text("Sil") }
                },
                dismissButton = { TextButton(onClick = { showClearConfirm = false }) { Text("Vazgeç") } }
            )
        }
        selected?.let { listing ->
            AlertDialog(
                onDismissRequest = { selected = null },
                title = { Text(listing.title) },
                text = {
                    Column(Modifier.fillMaxWidth().heightIn(max = 560.dp).verticalScroll(rememberScrollState())) {
                        val favoriteIds = localPrefs.getStringSet("favorite_ids", emptySet()) ?: emptySet()
                        val favoriteKey = listing.id.toString()
                        val isFavorite = favoriteIds.contains(favoriteKey)
                        OutlinedButton(onClick = {
                            val current = (localPrefs.getStringSet("favorite_ids", emptySet()) ?: emptySet()).toMutableSet()
                            if (current.contains(favoriteKey)) current.remove(favoriteKey)
                            else if (current.size < 2) current.add(favoriteKey)
                            else Toast.makeText(context, "Ücretsiz kullanımda en fazla 2 ilan favorilenebilir.", Toast.LENGTH_LONG).show()
                            localPrefs.edit().putStringSet("favorite_ids", current).apply()
                            refreshKey++
                        }, modifier = Modifier.fillMaxWidth()) {
                            Text(if (isFavorite) "Favorilerden çıkar" else "Favorilere ekle (${favoriteIds.size}/2)")
                        }
                        Text(listing.institution, fontWeight = FontWeight.SemiBold)
                        if (!listing.city.isNullOrBlank()) Text("Şehir: ${listing.city}")
                        if (!listing.institutionType.isNullOrBlank()) Text("Kurum türü: ${listing.institutionType}")
                        if (listing.description.isNotBlank()) Text(listing.description)
                        val appliedKey = "applied_${listing.id}"
                        val isApplied = localPrefs.getBoolean(appliedKey, false)
                        var applicationNote by remember(listing.id) { mutableStateOf(localPrefs.getString("note_${listing.id}", "") ?: "") }
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text(if (isApplied) "Başvuru durumun: Başvurdum" else "Başvuru durumun: Başvurmadım",
                                style = MaterialTheme.typography.labelLarge)
                            TextButton(onClick = { localPrefs.edit().putBoolean(appliedKey, !isApplied).apply(); refreshKey++ }) {
                                Text(if (isApplied) "İşareti kaldır" else "Başvurdum")
                            }
                        }
                        OutlinedTextField(applicationNote, { applicationNote = it },
                            modifier = Modifier.fillMaxWidth(), label = { Text("Bu ilan için kişisel notun") })
                        TextButton(onClick = { localPrefs.edit().putString("note_${listing.id}", applicationNote).apply() }) {
                            Text("Notu kaydet")
                        }
                        listing.recruitmentType?.let { Text("Alım türü: $it") }
                        listing.vacancyCount?.let { Text("Kontenjan: $it kişi") }
                        listing.applicationMethod?.let { Text("Başvuru yöntemi: $it") }
                        listing.deadline?.let {
                            Text("Son başvuru: $it")
                            deadlineCountdown(it)?.let { remaining -> Text(remaining, fontWeight = FontWeight.Bold) }
                        }
                        Text("Güvenlik uyarısı: Başvuruyu yalnızca resmî kurum bağlantısından yapın. Para veya kişisel ödeme isteyen ilanlara dikkat edin.",
                            color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                        OutlinedButton(onClick = {
                            val now = Calendar.getInstance()
                            DatePickerDialog(context, { _, year, month, day ->
                                val chosen = Calendar.getInstance().apply { set(year, month, day, 9, 0, 0); set(Calendar.MILLISECOND, 0) }
                                TimePickerDialog(context, { _, hour, minute ->
                                    chosen.set(Calendar.HOUR_OF_DAY, hour)
                                    chosen.set(Calendar.MINUTE, minute)
                                    if (chosen.timeInMillis <= System.currentTimeMillis()) {
                                        Toast.makeText(context, "İleri bir tarih ve saat seç.", Toast.LENGTH_SHORT).show()
                                    } else {
                                        if (Build.VERSION.SDK_INT >= 33 &&
                                            context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                                            (context as? Activity)?.requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 1001)
                                        }
                                        scheduleLocalReminder(context, listing.id, listing.title, chosen.timeInMillis)
                                    }
                                }, 9, 0, true).show()
                            }, now.get(Calendar.YEAR), now.get(Calendar.MONTH), now.get(Calendar.DAY_OF_MONTH)).show()
                        }, modifier = Modifier.fillMaxWidth()) { Text("Bu ilan için hatırlatıcı kur") }
                        if (listing.sourceUrl.isNotBlank()) {
                            TextButton(onClick = { runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(listing.sourceUrl))) } }) { Text("Resmî ilana git") }
                        }
                        listing.pdfUrl?.let { pdf ->
                            TextButton(onClick = { runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(pdf))) } }) { Text("PDF ilanını aç") }
                        }
                        TextButton(onClick = {
                            val message = "${listing.institution} - ${listing.title}\n${listing.sourceUrl}"
                            val send = Intent(Intent.ACTION_SEND).apply { type = "text/plain"; putExtra(Intent.EXTRA_TEXT, message) }
                            runCatching { context.startActivity(Intent.createChooser(send, "İlanı paylaş")) }
                        }) { Text("WhatsApp / paylaş") }
                        if (listing.sourceUrl.isNotBlank()) Text("Resmî kaynak: ${listing.sourceUrl}", style = MaterialTheme.typography.bodySmall)
                        if (listing.lastCheckedAt.isNotBlank()) Text("Son kontrol: ${listing.lastCheckedAt}", style = MaterialTheme.typography.bodySmall)
                        Spacer(Modifier.height(16.dp))
                        Text("Uygunluğunu ön değerlendir", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                        Text("Bilgilerin yalnızca bu kontrol isteğinde sunucuya gönderilir; profil olarak kaydedilmez.")
                        OutlinedTextField(birthDate, { birthDate = it }, label = { Text("Doğum tarihi (YYYY-AA-GG)") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                        OutlinedTextField(education, { education = it }, label = { Text("Öğrenim düzeyi") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                        OutlinedTextField(department, { department = it }, label = { Text("Bölüm") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                        Text("KPSS bilgisi (isteğe bağlı)", style = MaterialTheme.typography.labelLarge)
                        OutlinedTextField(kpssType, { kpssType = it }, label = { Text("Puan türü (örn. P3)") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                        OutlinedTextField(kpssYear, { kpssYear = it }, label = { Text("Sınav yılı") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                        OutlinedTextField(kpssScore, { kpssScore = it }, label = { Text("KPSS puanı") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                        Spacer(Modifier.height(8.dp))
                        Button(enabled = !evaluating, modifier = Modifier.fillMaxWidth(), onClick = {
                            val profile = JSONObject()
                            if (birthDate.isNotBlank()) profile.put("birth_date", birthDate.trim())
                            if (education.isNotBlank()) profile.put("education_level", education.trim())
                            if (department.isNotBlank()) profile.put("department", department.trim())
                            if (kpssType.isNotBlank() || kpssYear.isNotBlank() || kpssScore.isNotBlank()) {
                                val score = JSONObject()
                                if (kpssType.isNotBlank()) score.put("score_type", kpssType.trim())
                                if (kpssYear.isNotBlank()) score.put("exam_year", kpssYear.trim().toIntOrNull() ?: -1)
                                if (kpssScore.isNotBlank()) score.put("score", kpssScore.trim().replace(',', '.').toDoubleOrNull() ?: -1.0)
                                profile.put("kpss_scores", JSONArray().put(score))
                            }
                            evaluating = true; result = null; error = null
                            scope.launch {
                                val checked = checkEligibility(listing.id, profile)
                                evaluating = false
                                checked.onSuccess { result = it }.onFailure { error = it.localizedMessage ?: "Değerlendirme yapılamadı." }
                            }
                        }) { Text(if (evaluating) "Değerlendiriliyor…" else "Uygunluğumu kontrol et") }
                        error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
                        result?.let { checked ->
                            val label = when (checked.status) {
                                "eligible" -> "Tanımlı şartlara göre uygun görünüyorsun"
                                "ineligible" -> "En az bir tanımlı şart karşılanmıyor"
                                else -> "Kesin değerlendirme için bilgi eksik"
                            }
                            Text(label, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            checked.reasons.forEach { Text("• $it") }
                            checked.missing.forEach { Text("Eksik bilgi: $it") }
                            Text(checked.disclaimer, style = MaterialTheme.typography.bodySmall)
                        }
                    }
                },
                confirmButton = { TextButton(onClick = { selected = null }) { Text("Kapat") } }
            )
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
