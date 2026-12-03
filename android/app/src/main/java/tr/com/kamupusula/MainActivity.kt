package tr.com.kamupusula

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

private data class JobListing(val institution: String, val title: String, val deadline: String)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { KamuPusulaApp() }
    }
}

@Composable
private fun KamuPusulaApp() {
    val sampleListings = remember {
        listOf(
            JobListing("Örnek kamu kurumu", "Uzman Yardımcısı Alımı", "Son başvuru: İlan kaynağını kontrol edin"),
            JobListing("Örnek üniversite", "Sözleşmeli Personel Alımı", "Son başvuru: İlan kaynağını kontrol edin")
        )
    }
    MaterialTheme {
        Scaffold { padding ->
            Column(Modifier.fillMaxSize().padding(padding).padding(20.dp)) {
                Text("KamuPusula", style = MaterialTheme.typography.headlineLarge, fontWeight = FontWeight.Bold)
                Text("Kamu personeli ilanlarını takip et", style = MaterialTheme.typography.bodyLarge)
                Spacer(Modifier.height(20.dp))
                OutlinedTextField(value = "", onValueChange = {}, enabled = false, modifier = Modifier.fillMaxWidth(), label = { Text("İlanlarda ara (yakında)") })
                Spacer(Modifier.height(12.dp))
                Text("Son ilanlar", style = MaterialTheme.typography.titleLarge)
                LazyColumn(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    items(sampleListings) { listing ->
                        Card(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(16.dp)) {
                                Text(listing.institution, style = MaterialTheme.typography.labelLarge)
                                Text(listing.title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                                Text(listing.deadline, style = MaterialTheme.typography.bodySmall)
                            }
                        }
                    }
                }
                Spacer(Modifier.height(12.dp))
                Text("Bu ekran prototiptir. Gerçek ilanlar API bağlantısı tamamlandığında gösterilecektir.", style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}
