package tr.com.kamupusula.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import tr.com.kamupusula.ui.theme.Design3Palette
import tr.com.kamupusula.ui.theme.KamuPusulaDesign3

@Composable
fun HeroSummaryCard(greeting: String, kpssSummary: String, matchingCount: Int, matchProgress: Float, modifier: Modifier = Modifier) {
    Box(
        modifier = modifier.fillMaxWidth().clip(RoundedCornerShape(24.dp))
            .background(Brush.linearGradient(listOf(Design3Palette.HeroGradientStart, Design3Palette.HeroGradientEnd)))
            .padding(20.dp)
    ) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
            Column(Modifier.weight(1f)) {
                Text("KamuPusula", color = Color.White, fontSize = 18.sp, fontWeight = FontWeight.Bold)
                Spacer(Modifier.height(4.dp))
                Text(greeting, color = Color.White.copy(alpha = .85f), fontSize = 14.sp)
                Spacer(Modifier.height(14.dp))
                Surface(color = Color.White.copy(alpha = .18f), shape = RoundedCornerShape(12.dp)) {
                    Text(kpssSummary, color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.SemiBold,
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp))
                }
            }
            Box(contentAlignment = Alignment.Center, modifier = Modifier.size(88.dp)) {
                CircularProgressIndicator(progress = { matchProgress.coerceIn(0f, 1f) }, modifier = Modifier.fillMaxSize(),
                    color = Color.White, trackColor = Color.White.copy(alpha = .22f), strokeWidth = 6.dp, strokeCap = StrokeCap.Round)
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(matchingCount.toString(), color = Color.White, fontSize = 20.sp, fontWeight = FontWeight.Bold)
                    Text("Uygun İlan", color = Color.White.copy(alpha = .9f), fontSize = 10.sp)
                }
            }
        }
    }
}

@Composable
fun ModernListingCard(
    initials: String, title: String, institution: String, city: String, matchLabel: String, deadlineLabel: String,
    isBookmarked: Boolean, onCardClick: () -> Unit, onBookmarkClick: () -> Unit, modifier: Modifier = Modifier
) {
    Surface(onClick = onCardClick, modifier = modifier.fillMaxWidth(), shape = RoundedCornerShape(18.dp),
        color = MaterialTheme.colorScheme.surface, border = BorderStroke(KamuPusulaDesign3.borderWidth, KamuPusulaDesign3.extended.cardBorder),
        shadowElevation = 2.dp) {
        Column(Modifier.padding(16.dp)) {
            Row(verticalAlignment = Alignment.Top) {
                Box(contentAlignment = Alignment.Center, modifier = Modifier.size(46.dp).clip(CircleShape)
                    .background(Design3Palette.HeroGradientStart.copy(alpha = .12f))) {
                    Text(initials, color = Design3Palette.HeroGradientStart, fontWeight = FontWeight.Bold, fontSize = 15.sp)
                }
                Spacer(Modifier.width(12.dp))
                Column(Modifier.weight(1f)) {
                    Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold, maxLines = 2, overflow = TextOverflow.Ellipsis)
                    Spacer(Modifier.height(2.dp))
                    Text(institution, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    Spacer(Modifier.height(4.dp))
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Rounded.LocationOn, null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(14.dp))
                        Spacer(Modifier.width(4.dp))
                        Text(city, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
            Spacer(Modifier.height(14.dp))
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    StatusPill(matchLabel, Design3Palette.MatchEmerald, Color.White)
                    StatusPill(deadlineLabel, Design3Palette.DeadlineAmberContainer, Color(0xFF92400E))
                }
                IconButton(onClick = onBookmarkClick, modifier = Modifier.size(36.dp)) {
                    Icon(if (isBookmarked) Icons.Rounded.Bookmark else Icons.Rounded.BookmarkBorder, "İlanı kaydet",
                        tint = if (isBookmarked) Design3Palette.HeroGradientStart else MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}

@Composable
private fun StatusPill(text: String, containerColor: Color, contentColor: Color) {
    Surface(color = containerColor, shape = RoundedCornerShape(50)) {
        Text(text, color = contentColor, fontSize = 12.sp, fontWeight = FontWeight.SemiBold,
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp))
    }
}

@Composable
fun FloatingBottomBar(selectedIndex: Int, onSelect: (Int) -> Unit, modifier: Modifier = Modifier) {
    val icons = listOf(Icons.Rounded.Home to "Ana Sayfa", Icons.Rounded.Search to "Keşfet",
        Icons.Rounded.Bookmark to "Takip", Icons.Rounded.Person to "Profil")
    Surface(modifier = modifier.padding(horizontal = 20.dp, vertical = 12.dp).fillMaxWidth()
        .shadow(10.dp, RoundedCornerShape(28.dp)), shape = RoundedCornerShape(28.dp),
        color = MaterialTheme.colorScheme.surface,
        border = BorderStroke(KamuPusulaDesign3.borderWidth, KamuPusulaDesign3.extended.cardBorder)) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.SpaceEvenly, verticalAlignment = Alignment.CenterVertically) {
            icons.forEachIndexed { index, (icon, label) ->
                val selected = index == selectedIndex
                IconButton(onClick = { onSelect(index) }, modifier = Modifier.clip(RoundedCornerShape(18.dp))
                    .background(if (selected) Design3Palette.HeroGradientStart.copy(alpha = .12f) else Color.Transparent)) {
                    Icon(icon, label, tint = if (selected) Design3Palette.HeroGradientStart else MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}
